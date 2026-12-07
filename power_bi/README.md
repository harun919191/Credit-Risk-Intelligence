# Historical portfolio analytics

The original native report displays observed Fully Paid and Charged Off outcomes for the selected 2013–2014 development population. The [original report screenshot](../screenshots/native-power-bi.png) is a detail of the retained save-and-reopen evidence.

Start with the [field and measure definitions](FIELD_MEASURE_DEFINITIONS.md), the [Power Query import definitions](definitions/power_query.m) and the [DAX measures](definitions/measures.dax). Independent counts use the appropriate fact table in the selected filter context. A zero denominator returns blank. The four overlapping facts must not be added together.

The source retains references to local input and verification assets for provenance. The import directory in the public Power Query copy uses a placeholder root. Native reports, tabular inputs and independent reference cell files are omitted, so refreshing the original report is outside the scope of this snapshot.
