/**
 * Scores the transactions in the open sheet with your own copy of the API (python -m sybil_sieve.api, behind a TLS proxy).
 * Extensions > Apps Script, paste this, then add the script properties API_URL and API_KEY under Project Settings.
 * The sheet needs from, to and timestamp columns in its first row. The scores go to a new sheet.
 */
function onOpen() {
  SpreadsheetApp.getUi().createMenu("Wallet check").addItem("Score this sheet", "scoreSheet").addToUi();
}

function scoreSheet() {
  const props = PropertiesService.getScriptProperties(), url = props.getProperty("API_URL"), key = props.getProperty("API_KEY"), ui = SpreadsheetApp.getUi();
  if (!url || !key) return ui.alert("Add API_URL and API_KEY to the script properties first.");
  const quote = (v) => `"${String(v instanceof Date ? v.toISOString() : v).replace(/"/g, '""')}"`;
  const csv = SpreadsheetApp.getActiveSheet().getDataRange().getValues().map((r) => r.map(quote).join(",")).join("\n");
  const res = UrlFetchApp.fetch(`${url}/v1/scan`, { method: "post", contentType: "application/json", headers: { Authorization: `Bearer ${key}` }, payload: JSON.stringify({ csv }), muteHttpExceptions: true });
  const body = JSON.parse(res.getContentText());
  if (res.getResponseCode() !== 200) return ui.alert(body.error);
  const rows = [["Wallet", "Score", "Verdict", "Main clue"], ...body.results.map((r) => [r.wallet, r.score, r.verdict, r.clue])];
  SpreadsheetApp.getActiveSpreadsheet().insertSheet().getRange(1, 1, rows.length, 4).setValues(rows);
}
