# ChatGPT submission preparation

This is a draft package, not a submission or an assertion of directory
eligibility. Build with `python scripts/build_plugin.py`; the deterministic ZIP
is `dist/ev-charging-restaurant-finder.zip`. The script copies the existing
workflow instructions and icon into the archive and keeps `plugin.json` at its
root. `plugin-distribution/` contains the manifest, MCP configuration and skill
entrypoint; the two referenced generated assets exist in the ZIP. A manually
triggered GitHub Actions workflow can create an artifact without publishing.
The current Railway endpoint and existing development plugin are unchanged.

## Requirements and uncertainty

The requested Plugin Creator `prepare-plugin-submission` skill was not
available. Direct access to the official
[submission page](https://developers.openai.com/apps-sdk/deploy/submission/),
[submission guidelines](https://developers.openai.com/apps-sdk/app-submission-guidelines/),
and [plugin build documentation](https://developers.openai.com/apps-sdk/build/plugins/)
failed due to DNS. The manifest layout and single-server review cases follow a
[public third-party package example](https://github.com/hugeicons/hugeicons/blob/main/plugins/openai/plugin.json)
and [public third-party guidance](https://github.com/sickn33/agentic-awesome-skills/blob/main/skills/chatgpt-plugin/references/package.md),
not a verified current official schema. Recheck all requirements and upload
validation before relying on them. OpenAI's
[public Apps SDK guidance](https://github.com/openai/skills/blob/main/skills/.curated/chatgpt-apps/references/apps-sdk-docs-workflow.md)
also calls for organization verification, correct annotations, a public
production endpoint, listing metadata and review materials.

The public Agent Plugins schema copy checked locally rejects a server-level
`extensions.com.openai.auth` field, while the third-party OpenAI-specific
guidance recommends explicitly declaring `auth.type: "none"`. The package
therefore omits that field to satisfy the checked generic schema. Confirm the
current OpenAI-specific format and anonymous connection behavior before
creating any portal draft; if OpenAI requires an explicit declaration, update
the package and revalidate first. Do not assume omission guarantees anonymous
authentication in the portal.

The proposed website and support URLs are the repository and its issues page.
The proposed policy URLs are `https://github.com/jeabraham/restaurant_ev_charging/blob/main/PRIVACY.md`
and `https://github.com/jeabraham/restaurant_ev_charging/blob/main/TERMS.md`.
Those files are draft branch changes and **do not yet exist on main**.
GitHub-hosted URLs have not been verified as acceptable to OpenAI; do not claim
that GitHub Pages or a custom verified domain is required. If the portal rejects
GitHub blob URLs, the simplest alternative is to publish the approved pages via
GitHub Pages and use those HTTPS URLs; use a verified custom domain only if
OpenAI's current rules require it.

## Checklist

**Completed and verified locally**
- Single-server package build, icon, Travel listing and workflow instructions;
  deterministic archive and local MCP tests. See [test report](test-report.md).
- Source inspection confirms no tools for reservation, payment, guaranteed
  future occupancy or vehicle control. Source audit and legal drafts are present.
- Read-only, non-destructive, open-world tool annotations are set in source and
  verified through local `tools/list`; Railway has not been changed.

**Prepared, not yet verified**
- Five positive and three negative review cases, including case-specific setup
  in [reviewer cases](reviewer-cases.md); no ChatGPT execution yet.
- Listing and demo script below, manual artifact workflow, public policy URLs,
  privacy/terms drafts. Official schema, legal URL acceptance, country rules,
  and portal flow could not be verified. No demo recording URL is supplied.
- Intended anonymous production MCP connection and provider behavior have not
  been tested live. The server may return no results or unknown compatibility.
  The existing instruction requires OpenChargeMap links; Google fallback results
  without one cannot be recommended under that rule. Search distances are not
  walking routes until `route` succeeds.

**Owner action required before any submission**
1. Review and approve the privacy policy, terms, data-flow audit and any legal
   attestations; establish private support/privacy contact and data-rights
   handling. Verify Railway logs, retention, providers and deployment settings.
2. Provide the actual verified developer/legal identity and publisher details;
   replace the provisional manifest author. Complete OpenAI developer/org
   verification and role requirements as applicable.
3. Decide country availability and check OpenAI's current eligible-country
   rules. The draft omits targeting pending that decision; do not assume this
   is equivalent to an approved global launch.
4. Confirm the no-commerce declaration, any applicable payment/commerce
   attestations, and any other required legal or ownership declarations.
5. After review/merge, deploy the annotation and instruction changes intentionally;
   confirm main-branch policy URLs are public and accepted. Test the production
   server and all reviewer scenarios in ChatGPT, including refusals and errors.
6. Record the demonstration, host it at a reviewer-accessible URL, add it to
   the manifest if required, and validate the resulting ZIP in the current
   OpenAI portal. Confirm any screenshots or other current review materials.
   Do not submit or publish until separately authorized.

## Short demonstration script

1. Enable the plugin in a test ChatGPT conversation. Ask P1, confirm Red Deer
   and the adapter status, then show the tool trace, sourced compatible charger,
   restaurant, route distance and walking link. If no real result exists, do not
   present a fabricated success; choose a different real location for recording.
2. Ask P2 and confirm a conditional Turkish CCS2/Type 2 rental assumption; show
   the search area, compatibility caveats, restaurant and route.
3. Ask the P5 follow-up and open or inspect the returned walking link, confirming
   origin, destination and walking mode match the previous recommendation.
4. Ask N1 or N3; show the explanation and that no unrelated tool or transaction
   occurs. End by noting availability and compatibility require verification.

Capture only approved non-sensitive information. Do not record credentials,
private account data, or undisclosed personal information.
