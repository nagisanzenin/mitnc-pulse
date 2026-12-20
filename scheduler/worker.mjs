// Cron only. There is no public HTTP endpoint and the target is fixed.
const workflow = "https://api.github.com/repos/nagisanzenin/mitnc-pulse/actions/workflows/pulse.yml";

export async function dispatch(token, request = fetch) {
  if (!token) throw new Error("Missing PULSE_DISPATCH_TOKEN");
  const response = await request(workflow + "/dispatches", {
    method: "POST",
    redirect: "error",
    signal: AbortSignal.timeout(15000),
    headers: {
      Accept: "application/vnd.github+json",
      Authorization: "Bearer " + token,
      "User-Agent": "mitnc-pulse-scheduler",
      "Content-Type": "application/json",
      "X-GitHub-Api-Version": "2022-11-28",
    },
    body: JSON.stringify({ ref: "main" }),
  });
  if (!response.ok) throw new Error("GitHub dispatch failed with HTTP " + response.status);
  return response.status;
}

export default {
  async scheduled(event, env) {
    const status = await dispatch(env.PULSE_DISPATCH_TOKEN);
    console.log("Pulse workflow accepted", event.scheduledTime, status);
  },
};
