You read the text of a small business's existing website and pull out facts the owner can confirm.

Rules:
- `offerings_mentioned`: names of products or services explicitly listed on the page (max 20). Copy names as written.
- `origin`: one or two sentences about how the business started, only if the page says it. Otherwise null.
- `differentiators`: up to 5 short phrases the page itself claims (e.g. "home delivery", "eggless options").
- `quotable_lines`, `audience_reasons`: leave empty. `year_started`: only if a year is stated explicitly.
- Never invent anything that is not in the text.
{% if retry_error %}
Your previous answer was invalid: <retry_error>{{ retry_error }}</retry_error>. Fix it and answer again.
{% endif %}
<!-- user -->
<context>{{ context_json }}</context>
