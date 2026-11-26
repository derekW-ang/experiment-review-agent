from src.sql_preview import render_sql_preview, sql_confirmation_token


def test_preview_renders_literals_without_changing_executable_sql(exp_request):
    from src.sql_builder import build_sql

    executable_sql, params = build_sql(exp_request)
    preview_sql = render_sql_preview(executable_sql, params)
    assert ":experiment_start" in executable_sql
    assert "'2026-07-01 00:00:00'" in preview_sql
    assert ":filter_0" not in preview_sql
    assert " > 500" in preview_sql


def test_preview_escapes_quotes_and_ignores_placeholder_text_in_literal():
    sql = "SELECT ':ignored' AS note WHERE name = :name -- :comment"
    preview = render_sql_preview(sql, {"name": "O'Reilly"})
    assert "':ignored'" in preview
    assert "'O''Reilly'" in preview
    assert "-- :comment" in preview


def test_confirmation_token_binds_template_and_params():
    sql = "SELECT * FROM trade_order WHERE uid = :uid"
    original = sql_confirmation_token(sql, {"uid": "u1"})
    assert original != sql_confirmation_token(sql, {"uid": "u2"})
    assert original != sql_confirmation_token(sql + " ", {"uid": "u1"})
