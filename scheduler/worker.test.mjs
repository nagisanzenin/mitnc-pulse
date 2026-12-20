import assert from "node:assert/strict";
import { test } from "node:test";
import worker, {dispatch} from "./worker.mjs";

test("the scheduler has no public HTTP handler", () => {
  assert.equal(worker.fetch, undefined);
});

test("dispatch only the fixed workflow on main", async () => {
  let calls=0;
  const status = await dispatch("test-only", async (url, request) => {
    calls++;
    assert.equal(url, "https://api.github.com/repos/nagisanzenin/mitnc-pulse/actions/workflows/pulse.yml/dispatches");
    assert.equal(request.method, "POST");
    assert.equal(request.redirect, "error");
    assert.equal(request.headers.Authorization, "Bearer test-only");
    assert.equal(JSON.parse(request.body).ref, "main");
    return new Response(null, {status:204});
  });
  assert.equal(calls,1);
  assert.equal(status,204);
});

test("absent credentials and rejected dispatches fail without exposing the token", async () => {
  await assert.rejects(dispatch(""), /Missing PULSE_DISPATCH_TOKEN/);
  for(const status of [401,403,422,429,500]){
    await assert.rejects(dispatch("test-only",async()=>new Response("test-only",{status})),
      {message:"GitHub dispatch failed with HTTP "+status});
  }
});
