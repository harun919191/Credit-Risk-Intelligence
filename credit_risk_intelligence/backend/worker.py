"""Single bounded worker, adapted from the preserved F4 implementation."""
import asyncio,concurrent.futures,copy,hashlib,threading,time
from service import ServiceError,canonical

class AssessmentWorker:
    """One worker, no work queue; transient bounded process-local retry cache only."""
    def __init__(self,engine,timeout=5.0):
        self.engine=engine;self.timeout=timeout;self.executor=concurrent.futures.ThreadPoolExecutor(max_workers=1,thread_name_prefix='assessment')
        self.lock=threading.Lock();self.busy=False;self.entries={};self.ttl=300.;self.max_entries=128;self.last_timing=None

    async def execute(self,request,request_id,key):
        self.engine.check_identity(request)
        digest=hashlib.sha256(canonical(request.model_dump())).hexdigest();start=time.monotonic();deadline=start+self.timeout
        with self.lock:
            self.entries={k:e for k,e in self.entries.items() if e['state']=='running' or start-e['created']<self.ttl}
            if key in self.entries:
                prior=self.entries[key]
                if prior['digest']!=digest:raise ServiceError(409,'IDEMPOTENCY_CONFLICT','This retry key was used for different content.')
                if prior['state']=='complete':return copy.deepcopy(prior['result'])
                raise ServiceError(409,'RETRY_NOT_COMPLETE','This retry key has no reusable completed result. Use a new key for a new submission.',prior['state']=='running')
            if self.busy:raise ServiceError(429,'WORKER_BUSY','The assessment worker remains occupied; retry later.',True)
            if len(self.entries)>=self.max_entries:
                # Never evict work in progress; the single busy guard already excludes it.
                oldest=min(self.entries,key=lambda k:self.entries[k]['created']);del self.entries[oldest]
            entry={'digest':digest,'created':start,'state':'running'};self.entries[key]=entry;self.busy=True
        try:future=self.executor.submit(self.engine.assess,request,request_id)
        except Exception:
            with self.lock:self.busy=False;entry['state']='failed'
            raise ServiceError(503,'WORKER_UNAVAILABLE','The assessment worker is unavailable.',True)
        def release(_future):
            with self.lock:self.busy=False
        future.add_done_callback(release)
        try:
            async_future=asyncio.wrap_future(future)
            # A timed-out/disconnected request must not leave an unobserved late exception.
            async_future.add_done_callback(lambda f:None if f.cancelled() else f.exception())
            result,timing=await asyncio.wait_for(asyncio.shield(async_future),timeout=max(0.,deadline-time.monotonic()))
            if time.monotonic()>deadline:raise asyncio.TimeoutError
            self.engine.check_identity(request)
            with self.lock:entry['state']='complete';entry['result']=copy.deepcopy(result)
            self.last_timing=timing
            return result
        except asyncio.TimeoutError:
            with self.lock:entry['state']='failed'
            raise ServiceError(504,'ASSESSMENT_TIMEOUT','Assessment deadline exceeded; no successful assessment was returned.',True)
        except asyncio.CancelledError:
            with self.lock:entry['state']='failed'
            raise
        except ServiceError:
            with self.lock:entry['state']='failed'
            raise
        except Exception:
            with self.lock:entry['state']='failed'
            raise ServiceError(500,'ASSESSMENT_FAILED','Assessment could not be completed safely.')

    def close(self):self.executor.shutdown(wait=True,cancel_futures=True)
