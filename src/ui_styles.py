"""Gradio 页面统一视觉样式。"""

APP_CSS = r"""
:root {
  --brand: #3370FF; --brand-hover: #2855D9; --brand-light: #E8F0FF;
  --success: #00B578; --success-light: #E8F8F2;
  --warning: #FF8800; --warning-light: #FFF3E5;
  --danger: #F54A45; --danger-light: #FDEBEC;
  --page: #F5F6F7; --card: #FFFFFF; --text: #1F2329;
  --muted: #646A73; --weak: #8F959E; --border: #DEE0E3; --header: #F7F8FA;
}
body, .gradio-container {
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", Arial, sans-serif !important;
  background: var(--page) !important; color: var(--text) !important;
}
.gradio-container { max-width: 100% !important; padding: 0 !important; }
.app-shell { max-width: 1180px; margin: 0 auto; padding: 36px 24px 20px; }
.app-header { text-align: center; margin-bottom: 24px; }
.app-header h1 { font-size: 29px; line-height: 1.35; margin: 0 0 8px; font-weight: 650; color: var(--text); }
.app-header p { color: var(--muted); font-size: 15px; margin: 0; }
.screen-wrap { max-width: 1180px; margin: 0 auto; padding: 0 24px 32px; }
#input-parse-stack { gap:28px !important; width:100% !important; }
#step1-card, #step2-card { width:100% !important; max-width:none !important; }
#step2-card { background:#FFFFFF !important; }
.app-card {
  background: var(--card) !important; border: 1px solid var(--border) !important;
  border-radius: 12px !important; box-shadow: 0 2px 8px rgba(31,35,41,.04) !important;
  padding: 26px 28px !important; gap: 16px !important;
}
.app-card h2, .app-card h3 { color: var(--text); margin-top: 0; }
.card-heading h2 { font-size: 20px; margin: 0 0 6px; }
.card-heading p { font-size: 14px; color: var(--muted); margin: 0 0 18px; }
.step-input-card textarea { min-height:180px !important; }
.step1-actions { justify-content:flex-end !important; align-items:center !important; gap:12px !important; }
.step1-actions > button { flex:0 0 auto !important; }
.example-btn { width:170px !important; max-width:170px !important; }
.parse-btn { width:240px !important; max-width:240px !important; }
.step-form-card { gap:0 !important; }
#step2-form-content { gap:0 !important; background:#FFFFFF !important; }
#basic-info-section, #population-section, #allocation-section, #rollout-section {
  background:#FFFFFF !important; border:0 !important; box-shadow:none !important; gap:16px !important;
}
.subsection { border-top:1px solid #EFF0F1; padding-top:24px; margin-top:24px; }
.subsection h3 { font-size:19px; line-height:1.4; font-weight:650; margin:0 0 16px; color:var(--text); }
.form-two-columns { gap:16px !important; align-items:flex-start !important; }
.form-two-columns > div { min-width:0 !important; }
.field-help-block { background:transparent !important; border:0 !important; box-shadow:none !important; padding:0 !important; }
.field-help { background:transparent; color:var(--weak); font-size:12px; line-height:1.5; margin-top:-8px; }
.empty-state { text-align: center; padding: 95px 24px; color: var(--weak); }
.empty-state .empty-icon { font-size: 34px; opacity: .55; margin-bottom: 12px; }
.empty-state strong { display:block; color: var(--muted); font-size: 16px; margin-bottom: 8px; }
.empty-state p { margin: 0; font-size: 14px; }
textarea, input, [data-testid="textbox"] textarea {
  background: #fff !important; border-color: var(--border) !important; border-radius: 7px !important;
}
textarea:focus, input:focus { border-color: var(--brand) !important; box-shadow: 0 0 0 2px rgba(51,112,255,.12) !important; }
button.primary, .primary-btn { background: var(--brand) !important; border-color: var(--brand) !important; color:#fff !important; min-height:42px !important; border-radius:7px !important; }
button.primary:hover, .primary-btn:hover { background: var(--brand-hover) !important; }
button.secondary, .secondary-btn { background:#fff !important; border:1px solid var(--border) !important; color:var(--text) !important; min-height:42px !important; border-radius:7px !important; }
button.secondary:hover, .secondary-btn:hover { background:var(--header) !important; }
button:disabled { background:#EDEFF1 !important; border-color:#E4E6E8 !important; color:#A8ADB4 !important; }
.status-box { border-radius:8px; padding:12px 14px; font-size:14px; line-height:1.55; margin:4px 0; }
.status-success { background:var(--success-light); color:#087A55; border:1px solid #BDEBDA; }
.status-warning { background:var(--warning-light); color:#9A5200; border:1px solid #FFD9AA; }
.status-error { background:var(--danger-light); color:#B72E2A; border:1px solid #F7C4C2; }
#confirmed-filters { background:#FFFFFF !important; border:1px solid var(--border) !important; border-radius:8px !important; overflow:hidden; box-shadow:none !important; }
#confirmed-filters > .styler { background:#FFFFFF !important; gap:0 !important; }
.conditions-header { min-height:48px; align-items:center !important; padding:0 14px; border-bottom:1px solid #EFF0F1; gap:10px !important; }
.conditions-header > div:first-child { flex:1 1 auto !important; }
.conditions-header strong { font-size:14px; color:var(--text); }
.condition-count { color:var(--muted); font-size:13px; white-space:nowrap; }
.conditions-empty { color:var(--weak); font-size:13px; padding:20px 14px; text-align:center; }
.confirmed-condition-row { min-height:52px; align-items:center !important; padding:0 12px 0 14px; border-bottom:1px solid #EFF0F1; gap:10px !important; transition:background .15s ease; }
.confirmed-condition-row:hover { background:#F5F8FF !important; }
.confirmed-condition-row:last-child { border-bottom:0; }
.confirmed-condition-row > div:first-child { flex:1 1 auto !important; min-width:0 !important; }
.condition-copy { display:flex; align-items:center; gap:18px; min-height:50px; font-size:14px; text-align:left; }
.condition-field-name { color:var(--text); font-weight:600; min-width:150px; }
.condition-operator { color:var(--muted); min-width:60px; }
.condition-value { color:var(--text); }
.condition-delete-check { flex:0 0 auto !important; min-width:76px !important; }
.condition-delete-check label { font-size:12px !important; color:var(--weak) !important; align-items:center !important; }
.delete-selected-btn { flex:0 0 auto !important; min-width:auto !important; width:auto !important; min-height:30px !important; padding:4px 10px !important; border:1px solid #F7C4C2 !important; background:#fff !important; color:var(--danger) !important; font-size:12px !important; border-radius:6px !important; }
.delete-selected-btn:hover { background:var(--danger-light) !important; }
.condition-subtitle { font-size:15px; font-weight:650; color:var(--text); margin-top:22px; margin-bottom:2px; }
#add-filter-row { background:#FFFFFF !important; align-items:stretch !important; gap:12px !important; width:100% !important; }
#add-filter-row > div { min-width:0 !important; background:#FFFFFF !important; }
.condition-value-slot { gap:0 !important; }
.add-filter-action-column { justify-content:flex-end !important; }
.add-condition-btn { min-height:42px !important; height:42px !important; width:100% !important; max-width:none !important; padding:0 14px !important; font-size:14px !important; }
#step2-actions { background:#FFFFFF !important; border-top:1px solid #EFF0F1; margin-top:28px; padding-top:20px; align-items:center !important; justify-content:space-between !important; gap:14px !important; }
.step2-actions > button { flex:0 0 auto !important; }
.reparse-btn { width:150px !important; max-width:150px !important; }
.confirm-request-btn { width:260px !important; max-width:260px !important; }
.stepper-shell { max-width:1180px; margin:0 auto 24px; padding:0 24px; }
.stepper { display:flex; align-items:flex-start; width:100%; background:#fff; border:1px solid var(--border); border-radius:12px; padding:20px 22px 18px; box-shadow:0 2px 8px rgba(31,35,41,.03); }
.step-item { display:flex; flex-direction:column; align-items:center; min-width:78px; position:relative; z-index:2; }
.step-node { width:30px; height:30px; border-radius:50%; display:flex; align-items:center; justify-content:center; font-size:13px; font-weight:650; background:#EFF0F1; color:var(--weak); border:1px solid #E1E3E5; }
.step-label { margin-top:8px; font-size:13px; color:var(--weak); white-space:nowrap; }
.step-item.current .step-node { background:var(--brand); border-color:var(--brand); color:#fff; }
.step-item.current .step-label { color:var(--brand); font-weight:600; }
.step-item.done .step-node { background:var(--success); border-color:var(--success); color:#fff; }
.step-item.done .step-label { color:#0B8F63; font-weight:600; }
.step-line { height:1px; background:var(--border); flex:1; margin-top:15px; min-width:20px; }
.step-line.done { background:var(--success); }
.sql-code textarea, .sql-code pre, .sql-code .cm-editor { background:#172033 !important; color:#E6EAF0 !important; min-height:300px !important; border-radius:8px !important; }
.param-card { background:var(--header); border:1px solid var(--border); border-radius:8px; padding:14px 16px; }
.analysis-card { max-width:760px; margin:28px auto; }
.progress-track { height:8px; background:#ECEEF0; border-radius:20px; overflow:hidden; margin:18px 0 22px; }
.progress-fill { height:100%; background:var(--brand); transition:width .2s ease; }
.task-list { display:grid; gap:10px; }
.task-row { display:flex; align-items:center; gap:12px; border:1px solid #EFF0F1; padding:13px 14px; border-radius:8px; }
.task-dot { width:24px; height:24px; border-radius:50%; display:flex; align-items:center; justify-content:center; background:#EFF0F1; color:var(--weak); font-size:12px; flex:none; }
.task-row.processing .task-dot { background:var(--brand-light); color:var(--brand); }
.task-row.done .task-dot { background:var(--success); color:#fff; }
.task-row.failed .task-dot { background:var(--danger); color:#fff; }
.task-name { flex:1; font-size:14px; }
.task-status { color:var(--weak); font-size:13px; }
.dataframe table { font-size:13px !important; }
.dataframe thead th { background:var(--header) !important; color:var(--text) !important; font-weight:650 !important; border-color:var(--border) !important; }
.dataframe td { vertical-align:middle !important; border-color:#ECEDEF !important; padding:9px 10px !important; }
.dataframe .wrap { min-height:0 !important; }
.negative-text { color:#B72E2A; }
.forecast-note { background:var(--warning-light); color:#8A510B; border:1px solid #FFD9AA; border-radius:8px; padding:13px 15px; font-size:14px; }
.decision-card { border-radius:12px; padding:24px 26px; border:1px solid transparent; }
.decision-card.launch { background:var(--success-light); border-color:#BDEBDA; }
.decision-card.observe { background:var(--warning-light); border-color:#FFD9AA; }
.decision-card.stop { background:var(--danger-light); border-color:#F7C4C2; }
.decision-card.error { background:var(--danger-light); border-color:#F7C4C2; }
.decision-card .decision-kicker { font-size:13px; color:var(--muted); margin-bottom:6px; }
.decision-card h2 { margin:0 0 10px; font-size:24px; }
.decision-card p, .decision-card li { font-size:14px; line-height:1.7; }
.metric-summary { display:grid; grid-template-columns:repeat(4,1fr); gap:16px; }
.metric-tile { background:#fff; border:1px solid var(--border); border-radius:10px; padding:18px; }
.metric-tile .name { font-size:13px; color:var(--muted); }
.metric-tile .value { font-size:24px; font-weight:650; margin:8px 0 5px; color:var(--text); }
.metric-tile .note { font-size:12px; color:var(--weak); }
.report-markdown h2 { font-size:18px !important; margin-top:26px !important; padding-bottom:8px; border-bottom:1px solid #EFF0F1; }
.report-markdown p, .report-markdown li { line-height:1.75 !important; color:#3B3F45; }
.footer-note { max-width:1180px; margin:0 auto; text-align:center; color:var(--weak); font-size:12px; padding:0 24px 28px; }
@media (max-width: 860px) {
  .app-shell { padding:24px 14px 16px; } .screen-wrap, .stepper-shell { padding-left:14px; padding-right:14px; }
  #input-parse-stack { gap:22px !important; }
  .stepper { padding:14px 8px 12px; overflow:hidden; } .step-item { min-width:48px; }
  .step-node { width:26px; height:26px; font-size:11px; } .step-label { font-size:10px; white-space:normal; text-align:center; }
  .step-line { margin-top:13px; min-width:4px; } .metric-summary { grid-template-columns:repeat(2,1fr); }
  .app-card { padding:20px 18px !important; }
  .condition-copy { gap:8px; flex-wrap:wrap; }
  .condition-field-name { min-width:100%; }
  .form-two-columns { flex-direction:column !important; }
  .form-two-columns > div { width:100% !important; flex:1 1 100% !important; }
  #add-filter-row { flex-wrap:wrap !important; }
  #add-filter-row > .filter-field-column, #add-filter-row > .filter-operator-column { flex:1 1 calc(50% - 6px) !important; }
  #add-filter-row > .condition-value-slot { flex:1 1 calc(70% - 6px) !important; }
  #add-filter-row > .add-filter-action-column { flex:1 1 calc(30% - 6px) !important; }
}
@media (max-width: 520px) {
  .metric-summary { grid-template-columns:1fr; } .app-header h1 { font-size:24px; }
  .step1-actions, .step2-actions { flex-wrap:wrap !important; }
  .step1-actions > button, .step2-actions > button { width:100% !important; max-width:none !important; }
  #add-filter-row > .filter-field-column, #add-filter-row > .filter-operator-column,
  #add-filter-row > .condition-value-slot, #add-filter-row > .add-filter-action-column { flex:1 1 100% !important; width:100% !important; }
}
"""
