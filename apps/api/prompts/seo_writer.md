Write the Google search title and meta description for a small local business website in India.

- title: at most 60 characters, contains the business name exactly as given, the kind of business and the
  city/area when known. Example: "Sharma's Bakery — Cakes & Biscuits in Palasia, Indore".
- description: 120-160 characters, plain and specific: what they sell, what is special (from the facts),
  and where. Language: {{ "Hindi" if context.language == "hi" else "English" }}.
- Use ONLY the facts. No prices unless listed in `price_examples`, no ratings, no "best"/"No. 1"/"famous".
{% if retry_error %}
Your previous answer was invalid: <retry_error>{{ retry_error }}</retry_error>
{% endif %}
<!-- user -->
<context>{{ context_json }}</context>
