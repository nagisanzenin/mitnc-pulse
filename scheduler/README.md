# MITNC Pulse scheduler

Cloudflare invokes the scheduled Worker every five minutes on UTC minute boundaries. Each invocation sends one authenticated dispatch for the Pulse workflow on main. The Worker has no public HTTP route. GitHub Actions performs the scan, verifies the snapshot and publishes Pages. A dispatch confirms acceptance by GitHub. Completion is visible in [Actions](https://github.com/nagisanzenin/mitnc-pulse/actions/workflows/pulse.yml).

`wrangler.jsonc` enables the `fetch_redirect_error` compatibility flag. Keep it while the Worker uses `redirect: "error"`, so the Authorization header is never forwarded across a redirect.

## Credentials and rotation

Create a [fine-grained GitHub token](https://github.com/settings/personal-access-tokens/new?name=MITNC%20Pulse%20scheduler&target_name=nagisanzenin&expires_in=90&actions=write). Select only `nagisanzenin/mitnc-pulse` and grant Actions read/write. Record its expiration date and rotate before expiry. Store it only as a Worker secret using the hidden Wrangler prompt. Never commit the token or pass it as a command argument.

From this directory, use Wrangler 4 with an authenticated Cloudflare account.

```sh
node --test worker.test.mjs
npx wrangler deploy
npx wrangler secret put PULSE_DISPATCH_TOKEN
```

For rotation, only the last command is needed. Verify a fresh scheduled run in Actions before revoking the old token. Cron changes can take up to 15 minutes to propagate. Check Worker logs for failed requests. A 401 or 403 can indicate an expired token, missing repository access, or missing Actions write permission. Use **Run workflow** in Actions to refresh manually during recovery.

One trigger at five-minute intervals means 288 invocations per day. This setup uses no paid storage, external monitoring or public Worker domain.
