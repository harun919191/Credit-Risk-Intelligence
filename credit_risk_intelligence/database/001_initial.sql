-- M31882 local academic history schema v1. Only the dedicated project database.
CREATE SCHEMA m31882;
REVOKE ALL ON SCHEMA m31882 FROM PUBLIC;
CREATE TABLE m31882.schema_meta (
  singleton boolean PRIMARY KEY DEFAULT true CHECK(singleton),
  version integer NOT NULL CHECK(version=1), migration_sha256 text NOT NULL CHECK(migration_sha256 ~ '^[a-f0-9]{64}$'),
  cluster_identity uuid NOT NULL, retention_hours integer NOT NULL CHECK(retention_hours=24)
);
CREATE TABLE m31882.contracts (
  contract_id text PRIMARY KEY, schema_sha256 text NOT NULL CHECK(schema_sha256 ~ '^[a-f0-9]{64}$'),
  schema_json jsonb NOT NULL, approval_reference text NOT NULL,
  UNIQUE(contract_id,schema_sha256)
);
CREATE TABLE m31882.bundles (
  bundle_id text PRIMARY KEY, contract_id text NOT NULL, contract_sha256 text NOT NULL,
  manifest_sha256 text NOT NULL, policy_id text NOT NULL, explainer_id text NOT NULL, background_id text NOT NULL,
  background_sha256 text NOT NULL, threshold double precision NOT NULL CHECK(threshold BETWEEN 0 AND 1),
  feature_keys text[] NOT NULL CHECK(cardinality(feature_keys) IN (4,6)),
  FOREIGN KEY(contract_id,contract_sha256) REFERENCES m31882.contracts(contract_id,schema_sha256),
  UNIQUE(bundle_id,contract_id,contract_sha256)
);
CREATE TABLE m31882.case_references (
  case_id uuid NOT NULL, catalogue_id text NOT NULL, catalogue_sha256 text NOT NULL,
  bundle_id text NOT NULL, contract_id text NOT NULL, contract_sha256 text NOT NULL,
  PRIMARY KEY(case_id,catalogue_sha256,bundle_id,contract_id,contract_sha256),
  FOREIGN KEY(bundle_id,contract_id,contract_sha256) REFERENCES m31882.bundles(bundle_id,contract_id,contract_sha256)
);
CREATE TABLE m31882.assessments (
  assessment_id uuid PRIMARY KEY, request_id uuid NOT NULL, mode text NOT NULL CHECK(mode IN ('manual','historical')),
  bundle_id text NOT NULL, contract_id text NOT NULL, contract_sha256 text NOT NULL,
  case_id uuid, catalogue_id text, catalogue_sha256 text,
  probability double precision NOT NULL CHECK(probability BETWEEN 0 AND 1),
  threshold double precision NOT NULL CHECK(threshold BETWEEN 0 AND 1), predicted_class integer NOT NULL CHECK(predicted_class IN (0,1)),
  base_value double precision NOT NULL CHECK(base_value BETWEEN 0 AND 1),
  result_json jsonb NOT NULL, result_sha256 text NOT NULL CHECK(result_sha256 ~ '^[a-f0-9]{64}$'),
  created_at timestamptz NOT NULL, expires_at timestamptz NOT NULL,
  CHECK(expires_at>created_at AND expires_at<=created_at+interval '24 hours'),
  CHECK(predicted_class=(probability>=threshold)::integer),
  CHECK((mode='manual' AND case_id IS NULL AND catalogue_id IS NULL AND catalogue_sha256 IS NULL) OR
        (mode='historical' AND case_id IS NOT NULL AND catalogue_id IS NOT NULL AND catalogue_sha256 IS NOT NULL)),
  CHECK(NOT (result_json ?| ARRAY['predictors','loan_status','source_record_ordinal','name','email'])),
  CHECK(result_json->>'saved'='true'),
  FOREIGN KEY(bundle_id,contract_id,contract_sha256) REFERENCES m31882.bundles(bundle_id,contract_id,contract_sha256),
  FOREIGN KEY(case_id,catalogue_sha256,bundle_id,contract_id,contract_sha256)
    REFERENCES m31882.case_references(case_id,catalogue_sha256,bundle_id,contract_id,contract_sha256)
);
CREATE INDEX assessment_expiry ON m31882.assessments(expires_at);
CREATE INDEX assessment_creation ON m31882.assessments(created_at DESC,assessment_id);
CREATE TABLE m31882.attributions (
  assessment_id uuid NOT NULL REFERENCES m31882.assessments(assessment_id) ON DELETE CASCADE,
  feature_key text NOT NULL, ordinal integer NOT NULL CHECK(ordinal BETWEEN 0 AND 5),
  contribution double precision NOT NULL CHECK(contribution BETWEEN -1 AND 1),
  PRIMARY KEY(assessment_id,feature_key),UNIQUE(assessment_id,ordinal)
);
CREATE TABLE m31882.retry_receipts (
  retry_key uuid PRIMARY KEY, request_digest text NOT NULL CHECK(request_digest ~ '^[a-f0-9]{64}$'),
  assessment_id uuid UNIQUE REFERENCES m31882.assessments(assessment_id), state text NOT NULL CHECK(state IN ('active','deleted')),
  created_at timestamptz NOT NULL, expires_at timestamptz NOT NULL,
  CHECK(expires_at>created_at AND expires_at<=created_at+interval '24 hours'),
  CHECK((state='active' AND assessment_id IS NOT NULL) OR (state='deleted' AND assessment_id IS NULL))
);
CREATE INDEX receipt_expiry ON m31882.retry_receipts(expires_at);

CREATE FUNCTION m31882.verify_complete() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE aid uuid; a m31882.assessments; b m31882.bundles; keys text[]; vals double precision[]; total double precision;
BEGIN
  aid:=COALESCE(NEW.assessment_id,OLD.assessment_id);
  SELECT * INTO a FROM m31882.assessments WHERE assessment_id=aid;
  IF NOT FOUND THEN RETURN NULL; END IF;
  SELECT * INTO b FROM m31882.bundles WHERE bundle_id=a.bundle_id;
  SELECT array_agg(feature_key ORDER BY ordinal),array_agg(contribution ORDER BY ordinal),sum(contribution)
    INTO keys,vals,total FROM m31882.attributions WHERE assessment_id=aid;
  IF keys IS DISTINCT FROM b.feature_keys OR abs(a.base_value+total-a.probability)>1e-10 OR a.threshold<>b.threshold THEN
    RAISE EXCEPTION 'Incomplete or inconsistent saved explanation';
  END IF;
  IF a.result_json->>'assessment_id' IS DISTINCT FROM aid::text OR a.result_json->>'mode' IS DISTINCT FROM a.mode OR
     (a.result_json->>'probability')::double precision IS DISTINCT FROM a.probability OR
     (a.result_json->>'threshold')::double precision IS DISTINCT FROM a.threshold OR
     (a.result_json->>'predicted_class')::integer IS DISTINCT FROM a.predicted_class OR
     a.result_json->>'bundle_id' IS DISTINCT FROM a.bundle_id OR a.result_json->>'contract_id' IS DISTINCT FROM a.contract_id OR
     jsonb_array_length(a.result_json->'explanation'->'contributions')<>cardinality(keys) THEN
    RAISE EXCEPTION 'Stored result linkage mismatch';
  END IF;
  FOR i IN 1..cardinality(keys) LOOP
    IF a.result_json->'explanation'->'contributions'->(i-1)->>'feature' IS DISTINCT FROM keys[i] OR
       (a.result_json->'explanation'->'contributions'->(i-1)->>'value')::double precision IS DISTINCT FROM vals[i] THEN
      RAISE EXCEPTION 'Stored attribution mismatch';
    END IF;
  END LOOP;
  RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER assessment_complete AFTER INSERT OR UPDATE ON m31882.assessments
  DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION m31882.verify_complete();
CREATE CONSTRAINT TRIGGER attribution_complete AFTER INSERT OR UPDATE OR DELETE ON m31882.attributions
  DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION m31882.verify_complete();
GRANT USAGE ON SCHEMA m31882 TO m31882_app;
GRANT SELECT ON m31882.schema_meta,m31882.contracts,m31882.bundles,m31882.case_references TO m31882_app;
GRANT SELECT,INSERT,DELETE ON m31882.assessments,m31882.attributions TO m31882_app;
GRANT SELECT,INSERT,UPDATE,DELETE ON m31882.retry_receipts TO m31882_app;
