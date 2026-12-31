/**
 * One-time setup in Shaun's Google account. Creates an unpublished Google Form
 * and a private response spreadsheet. No emails, triggers or public sheet sharing.
 * Review and publish the form ONLY (not the response spreadsheet) afterwards.
 */
function createRenewalReminderSystem() {
  const props = PropertiesService.getScriptProperties();
  if (props.getProperty('LPB_FORM_ID') || props.getProperty('LPB_SHEET_ID')) {
    console.log('Already initialized or partially initialized. Check Script Properties and existing files before rerunning.');
    return;
  }
  const sheet = SpreadsheetApp.create('Lubbock Power Broker — Private Renewal Reminders');
  props.setProperty('LPB_SHEET_ID', sheet.getId());
  sheet.setSpreadsheetTimeZone('America/Chicago');
  const guide = sheet.getSheets()[0].setName('Read me');
  guide.getRange(1,1,8,1).setValues([
    ['PRIVATE: Customer contact and consent records. Do not publish, export to GitHub, or share publicly.'],
    ['The Form Responses tab is the source of truth. Review submissions manually.'],
    ['For a known contract end date, plan to review 45–60 days before expiry; verify the exact date and terms first.'],
    ['For unknown dates, follow up only about the requested reminder and confirm the expiration.'],
    ['Copy eligible submissions to the private Reminder queue; record sent date, opt-out and notes.'],
    ['Never contact a person marked Opted out; honor requests promptly. Do not enroll people automatically.'],
    ['No automated emails or triggers are installed.'],
    ['Use the form responder link publicly, never the Form edit link or this spreadsheet link.']
  ]);
  guide.setColumnWidth(1,780); guide.getRange('A1:A8').setWrap(true); guide.autoResizeRows(1,8);
  guide.getRange('A1').setFontWeight('bold').setBackground('#cde8df');
  const queue = sheet.insertSheet('Reminder queue');
  queue.getRange(1,1,1,10).setValues([['Response timestamp','Email','ZIP','Contract end (verify)','Review date (60 days before)','Status','Last contact','Opt-out date','Source','Notes']]);
  queue.setFrozenRows(1);
  queue.getRange('A1:J1').setBackground('#173047').setFontColor('#ffffff').setFontWeight('bold').setWrap(true);
  queue.setColumnWidths(1,10,160); queue.setColumnWidth(2,240); queue.setColumnWidth(10,300);
  queue.getRange('D2:E1000').setNumberFormat('mmm d, yyyy');
  queue.getRange('E2').setFormula('=ARRAYFORMULA(IF(D2:D="","",D2:D-60))');
  queue.getRange('F2:F1000').setDataValidation(SpreadsheetApp.newDataValidation().requireValueInList(['New','Date unknown','Ready for review','Reminder sent','Closed','Opted out'],true).setAllowInvalid(false).build());
  const form = FormApp.create('Free electricity renewal reminder | Lubbock Power Broker', false);
  props.setProperty('LPB_FORM_ID',form.getId());
  form.setDescription('Not ready to switch electricity plans? Ask Shaun Morgan, Lubbock Power Broker (BR250117), to remind you when it is time to review your contract. This is free, optional and not an enrollment or authorization to switch. We use your information only to respond to this reminder request. You can opt out by calling 806-319-5429. Do not enter account numbers, bills, or other private documents.');
  form.setCollectEmail(false).setLimitOneResponsePerUser(false).setPublishingSummary(false).setAllowResponseEdits(false).setShowLinkToRespondAgain(false);
  form.setConfirmationMessage('Thanks! Shaun will review your request. This does not change your electricity plan. To stop reminders, call 806-319-5429.');
  form.addTextItem().setTitle('Email address').setRequired(true).setValidation(FormApp.createTextValidation().requireTextIsEmail().build());
  form.addTextItem().setTitle('Service ZIP code').setRequired(true).setValidation(FormApp.createTextValidation().requireTextMatchesPattern('^[0-9]{5}$').build());
  form.addDateItem().setTitle('Contract end date (if known)').setIncludesYear(true).setHelpText('Leave blank if unknown. If you only know the month, enter an approximate date and indicate that below.').setRequired(false);
  form.addMultipleChoiceItem().setTitle('How certain is your contract end date?').setChoiceValues(['Exact date','Approximate month','Unknown']).setRequired(true);
  form.addMultipleChoiceItem().setTitle('Typical monthly electricity usage (optional)').setChoiceValues(['Under 500 kWh','500–999 kWh','1,000–1,999 kWh','2,000+ kWh','Not sure']).setRequired(false);
  form.addMultipleChoiceItem().setTitle('How did you hear about us? (optional)').setChoiceValues(['Lubbock Power Broker Facebook page','Rate dashboard','Friend or referral','Other']).setRequired(false);
  form.addCheckboxItem().setTitle('Reminder permission').setChoiceValues(['I agree that Lubbock Power Broker may email me about my electricity contract renewal. I can opt out at any time.']).setRequired(true);
  form.setDestination(FormApp.DestinationType.SPREADSHEET, sheet.getId());
  console.log('FORM EDIT (private): ' + form.getEditUrl());
  console.log('RESPONSE SHEET (private): ' + sheet.getUrl());
  console.log('RESPONDER URL (publish and test signed out first): ' + form.getPublishedUrl());
}
