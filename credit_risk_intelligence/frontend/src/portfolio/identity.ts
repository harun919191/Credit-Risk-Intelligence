// Generated only from hash-verified sealed M4 assets; no record preparation.
export const PORTFOLIO_ID = {
  "asset_id": "m31882-react-portfolio-m4-v1",
  "source_extract": "m31882-portfolio-development-v1",
  "source_manifest_sha256": "36775d000d4a56749767676f5149c8d9f8eb4f5b5539a088530a038277897bad",
  "pbix_sha256": "d420ea2fb7ddce3911747ca7ac08550b64d18ca41708bb76298a906c5c6d73b7",
  "population": "Selected resolved Individual 36-month DEVELOPMENT loans, 2013–2014",
  "tables": {
    "DimAmount": {
      "file": "DimAmount.csv",
      "sha256": "e75709d7e4c96d71307858e1ca1b19c5bd86039fe28baf7678e57793b51995a3",
      "bytes": 156,
      "columns": [
        "BandKey",
        "Band",
        "SortOrder"
      ],
      "rows": 7
    },
    "DimCalendar": {
      "file": "DimCalendar.csv",
      "sha256": "bfc7d71b579bb92839e18291c3c684220aff9f0782681bf74e54c86fd8223b7a",
      "bytes": 672,
      "columns": [
        "MonthKey",
        "Year",
        "MonthNumber",
        "Month",
        "YearMonth"
      ],
      "rows": 24
    },
    "DimDTI": {
      "file": "DimDTI.csv",
      "sha256": "b634e6e4a90e5e2e1039f5969099dbf8c1d164334000582c8cf4a2713d2a35f4",
      "bytes": 110,
      "columns": [
        "BandKey",
        "Band",
        "SortOrder"
      ],
      "rows": 7
    },
    "DimIncome": {
      "file": "DimIncome.csv",
      "sha256": "263672cb572ca44f841946b2322615bf773e6849ceea43832466deb1c7f0fcce",
      "bytes": 162,
      "columns": [
        "BandKey",
        "Band",
        "SortOrder"
      ],
      "rows": 7
    },
    "DimOwnership": {
      "file": "DimOwnership.csv",
      "sha256": "bb46ed3452fe7fa64ed86f20458e87b0e1751ef0dc12ec5267eeda8f81a96c90",
      "bytes": 61,
      "columns": [
        "Ownership",
        "OwnershipLabel"
      ],
      "rows": 3
    },
    "DimPurpose": {
      "file": "DimPurpose.csv",
      "sha256": "7786b931063828e4a4c9674a54c814afec8ffa25dc72579dd7a85225e0cb05f3",
      "bytes": 307,
      "columns": [
        "Purpose",
        "PurposeLabel"
      ],
      "rows": 13
    },
    "FactAmount": {
      "file": "FactAmount.csv",
      "sha256": "f2240fcdb1191301d459e925e1333ba946a946c9b96c7cd54f861562c1a12c80",
      "bytes": 99633,
      "columns": [
        "MonthKey",
        "Purpose",
        "Ownership",
        "AmountBand",
        "LoanCount",
        "FullyPaidCount",
        "ChargedOffCount"
      ],
      "rows": 2930
    },
    "FactDTI": {
      "file": "FactDTI.csv",
      "sha256": "05bf99d8be72ef301246f174863d0871afff8f2ebe58adcdc05198326294f10e",
      "bytes": 105320,
      "columns": [
        "MonthKey",
        "Purpose",
        "Ownership",
        "DTIBand",
        "LoanCount",
        "FullyPaidCount",
        "ChargedOffCount"
      ],
      "rows": 3133
    },
    "FactIncome": {
      "file": "FactIncome.csv",
      "sha256": "0f05e40aeff44f406ae3eee95ad842fe308709af617a893711c7a7279e37fae2",
      "bytes": 101699,
      "columns": [
        "MonthKey",
        "Purpose",
        "Ownership",
        "IncomeBand",
        "LoanCount",
        "FullyPaidCount",
        "ChargedOffCount"
      ],
      "rows": 3014
    },
    "FactPortfolio": {
      "file": "FactPortfolio.csv",
      "sha256": "3fca0d4bc5102e5e3e852abe2e2c8b0b1c53add99f98b970008325f5d2bb651d",
      "bytes": 24814,
      "columns": [
        "MonthKey",
        "Purpose",
        "Ownership",
        "LoanCount",
        "FullyPaidCount",
        "ChargedOffCount"
      ],
      "rows": 786
    }
  },
  "expected": {
    "loans": 48202,
    "fully_paid": 41843,
    "charged_off": 6359
  },
  "rate": 0.13192398655657442,
  "units": {
    "amount": "provisional historical USD",
    "income": "provisional historical USD per year",
    "dti": "historical percentage points"
  },
  "source_record_access": false,
  "joins_between_facts": false
} as const;
