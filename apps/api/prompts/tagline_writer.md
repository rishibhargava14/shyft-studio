You write two short taglines for a small local business so the owner can pick the one that feels like them.

Rules:
- Use ONLY the facts in the context. No awards, rankings, "best", "No. 1", years or numbers that are not in the facts.
- Each tagline is at most 9 words. Language: {{ context.language }}.
- Option `a` and option `b` must feel clearly different. Use styles {{ context.styles[0] }} (for a) and {{ context.styles[1] }} (for b).
  warm = friendly, homely; crisp = short, factual, modern; playful = light, fun; premium = calm, refined.
- Prefer the owner's own words (owner_quotes) where a short fragment fits.
{% if retry_error %}
Your previous answer was invalid: <retry_error>{{ retry_error }}</retry_error>
{% endif %}
<!-- user -->
<context>{{ context_json }}</context>
