// DimAmount
let
 Source = Csv.Document(File.Contents("C:/FYP_LOCAL_ONLY\07_CODE_AND_NOTEBOOKS\powerbi_m4_2026-10-18\data\DimAmount.csv"),[Delimiter=",", Columns=3, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
 Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
 Checked = if Table.ColumnNames(Headers) = {"BandKey", "Band", "SortOrder"} then Headers else error "Aggregate schema mismatch",
 Typed = Table.TransformColumnTypes(Checked, {{"BandKey", Int64.Type}, {"Band", type text}, {"SortOrder", Int64.Type}}, "en-US"),
 Guarded = if true then Typed else error "Aggregate population/count reconciliation failed"
in
 Guarded

// DimCalendar
let
 Source = Csv.Document(File.Contents("C:/FYP_LOCAL_ONLY\07_CODE_AND_NOTEBOOKS\powerbi_m4_2026-10-18\data\DimCalendar.csv"),[Delimiter=",", Columns=5, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
 Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
 Checked = if Table.ColumnNames(Headers) = {"MonthKey", "Year", "MonthNumber", "Month", "YearMonth"} then Headers else error "Aggregate schema mismatch",
 Typed = Table.TransformColumnTypes(Checked, {{"MonthKey", Int64.Type}, {"Year", Int64.Type}, {"MonthNumber", Int64.Type}, {"Month", type text}, {"YearMonth", type text}}, "en-US"),
 Guarded = if true then Typed else error "Aggregate population/count reconciliation failed"
in
 Guarded

// DimDTI
let
 Source = Csv.Document(File.Contents("C:/FYP_LOCAL_ONLY\07_CODE_AND_NOTEBOOKS\powerbi_m4_2026-10-18\data\DimDTI.csv"),[Delimiter=",", Columns=3, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
 Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
 Checked = if Table.ColumnNames(Headers) = {"BandKey", "Band", "SortOrder"} then Headers else error "Aggregate schema mismatch",
 Typed = Table.TransformColumnTypes(Checked, {{"BandKey", Int64.Type}, {"Band", type text}, {"SortOrder", Int64.Type}}, "en-US"),
 Guarded = if true then Typed else error "Aggregate population/count reconciliation failed"
in
 Guarded

// DimIncome
let
 Source = Csv.Document(File.Contents("C:/FYP_LOCAL_ONLY\07_CODE_AND_NOTEBOOKS\powerbi_m4_2026-10-18\data\DimIncome.csv"),[Delimiter=",", Columns=3, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
 Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
 Checked = if Table.ColumnNames(Headers) = {"BandKey", "Band", "SortOrder"} then Headers else error "Aggregate schema mismatch",
 Typed = Table.TransformColumnTypes(Checked, {{"BandKey", Int64.Type}, {"Band", type text}, {"SortOrder", Int64.Type}}, "en-US"),
 Guarded = if true then Typed else error "Aggregate population/count reconciliation failed"
in
 Guarded

// DimOwnership
let
 Source = Csv.Document(File.Contents("C:/FYP_LOCAL_ONLY\07_CODE_AND_NOTEBOOKS\powerbi_m4_2026-10-18\data\DimOwnership.csv"),[Delimiter=",", Columns=2, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
 Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
 Checked = if Table.ColumnNames(Headers) = {"Ownership", "OwnershipLabel"} then Headers else error "Aggregate schema mismatch",
 Typed = Table.TransformColumnTypes(Checked, {{"Ownership", type text}, {"OwnershipLabel", type text}}, "en-US"),
 Guarded = if true then Typed else error "Aggregate population/count reconciliation failed"
in
 Guarded

// DimPurpose
let
 Source = Csv.Document(File.Contents("C:/FYP_LOCAL_ONLY\07_CODE_AND_NOTEBOOKS\powerbi_m4_2026-10-18\data\DimPurpose.csv"),[Delimiter=",", Columns=2, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
 Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
 Checked = if Table.ColumnNames(Headers) = {"Purpose", "PurposeLabel"} then Headers else error "Aggregate schema mismatch",
 Typed = Table.TransformColumnTypes(Checked, {{"Purpose", type text}, {"PurposeLabel", type text}}, "en-US"),
 Guarded = if true then Typed else error "Aggregate population/count reconciliation failed"
in
 Guarded

// FactAmount
let
 Source = Csv.Document(File.Contents("C:/FYP_LOCAL_ONLY\07_CODE_AND_NOTEBOOKS\powerbi_m4_2026-10-18\data\FactAmount.csv"),[Delimiter=",", Columns=7, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
 Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
 Checked = if Table.ColumnNames(Headers) = {"MonthKey", "Purpose", "Ownership", "AmountBand", "LoanCount", "FullyPaidCount", "ChargedOffCount"} then Headers else error "Aggregate schema mismatch",
 Typed = Table.TransformColumnTypes(Checked, {{"MonthKey", Int64.Type}, {"Purpose", type text}, {"Ownership", type text}, {"AmountBand", Int64.Type}, {"LoanCount", Int64.Type}, {"FullyPaidCount", Int64.Type}, {"ChargedOffCount", Int64.Type}}, "en-US"),
 Guarded = if List.AllTrue(List.Transform(Typed[LoanCount], each _ > 0)) and List.AllTrue(List.Transform(Table.ToRecords(Typed), each [LoanCount] = [FullyPaidCount] + [ChargedOffCount] and [FullyPaidCount] >= 0 and [ChargedOffCount] >= 0)) and List.Sum(Typed[LoanCount]) = 48202 then Typed else error "Aggregate population/count reconciliation failed"
in
 Guarded

// FactDTI
let
 Source = Csv.Document(File.Contents("C:/FYP_LOCAL_ONLY\07_CODE_AND_NOTEBOOKS\powerbi_m4_2026-10-18\data\FactDTI.csv"),[Delimiter=",", Columns=7, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
 Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
 Checked = if Table.ColumnNames(Headers) = {"MonthKey", "Purpose", "Ownership", "DTIBand", "LoanCount", "FullyPaidCount", "ChargedOffCount"} then Headers else error "Aggregate schema mismatch",
 Typed = Table.TransformColumnTypes(Checked, {{"MonthKey", Int64.Type}, {"Purpose", type text}, {"Ownership", type text}, {"DTIBand", Int64.Type}, {"LoanCount", Int64.Type}, {"FullyPaidCount", Int64.Type}, {"ChargedOffCount", Int64.Type}}, "en-US"),
 Guarded = if List.AllTrue(List.Transform(Typed[LoanCount], each _ > 0)) and List.AllTrue(List.Transform(Table.ToRecords(Typed), each [LoanCount] = [FullyPaidCount] + [ChargedOffCount] and [FullyPaidCount] >= 0 and [ChargedOffCount] >= 0)) and List.Sum(Typed[LoanCount]) = 48202 then Typed else error "Aggregate population/count reconciliation failed"
in
 Guarded

// FactIncome
let
 Source = Csv.Document(File.Contents("C:/FYP_LOCAL_ONLY\07_CODE_AND_NOTEBOOKS\powerbi_m4_2026-10-18\data\FactIncome.csv"),[Delimiter=",", Columns=7, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
 Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
 Checked = if Table.ColumnNames(Headers) = {"MonthKey", "Purpose", "Ownership", "IncomeBand", "LoanCount", "FullyPaidCount", "ChargedOffCount"} then Headers else error "Aggregate schema mismatch",
 Typed = Table.TransformColumnTypes(Checked, {{"MonthKey", Int64.Type}, {"Purpose", type text}, {"Ownership", type text}, {"IncomeBand", Int64.Type}, {"LoanCount", Int64.Type}, {"FullyPaidCount", Int64.Type}, {"ChargedOffCount", Int64.Type}}, "en-US"),
 Guarded = if List.AllTrue(List.Transform(Typed[LoanCount], each _ > 0)) and List.AllTrue(List.Transform(Table.ToRecords(Typed), each [LoanCount] = [FullyPaidCount] + [ChargedOffCount] and [FullyPaidCount] >= 0 and [ChargedOffCount] >= 0)) and List.Sum(Typed[LoanCount]) = 48202 then Typed else error "Aggregate population/count reconciliation failed"
in
 Guarded

// FactPortfolio
let
 Source = Csv.Document(File.Contents("C:/FYP_LOCAL_ONLY\07_CODE_AND_NOTEBOOKS\powerbi_m4_2026-10-18\data\FactPortfolio.csv"),[Delimiter=",", Columns=6, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
 Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
 Checked = if Table.ColumnNames(Headers) = {"MonthKey", "Purpose", "Ownership", "LoanCount", "FullyPaidCount", "ChargedOffCount"} then Headers else error "Aggregate schema mismatch",
 Typed = Table.TransformColumnTypes(Checked, {{"MonthKey", Int64.Type}, {"Purpose", type text}, {"Ownership", type text}, {"LoanCount", Int64.Type}, {"FullyPaidCount", Int64.Type}, {"ChargedOffCount", Int64.Type}}, "en-US"),
 Guarded = if List.AllTrue(List.Transform(Typed[LoanCount], each _ > 0)) and List.AllTrue(List.Transform(Table.ToRecords(Typed), each [LoanCount] = [FullyPaidCount] + [ChargedOffCount] and [FullyPaidCount] >= 0 and [ChargedOffCount] >= 0)) and List.Sum(Typed[LoanCount]) = 48202 then Typed else error "Aggregate population/count reconciliation failed"
in
 Guarded