const assert = require("node:assert/strict");
const fs = require("node:fs");
const dir = "src/valtoryn_facility/valtoryn_facility/dashboard/";
const js = fs.readFileSync(dir+"app.js", "utf8");
assert.match(fs.readFileSync(dir+"index.html","utf8"), /id="ops-feedback"/);
const code = js.slice(js.indexOf("let opsRequestId ="), js.indexOf("function renderEnterpriseOps()"));
const state = {}, list = {}, filter = {};
let calls = [], message = "", failure = "", release;
const get = id => ({"ops-severity-filter":filter,"ops-notifications-list":list})[id];
async function api(path) {
  calls.push(path);
  if (path.includes("notifications")) {
    if (failure === "http") return {ok:false,status:400};
    if (failure === "network") throw Error("offline");
    if (failure === "slow") await new Promise(resolve => { release = resolve; });
  }
  return {
    ok: true,
    data: {
      notifications: ["notification:" + path],
      incidents: ["incident:" + path],
    },
  };
}
const run = Function("state","$","apiFetch","renderEnterpriseOps","showBanner","hideBanner",
  code+"\nreturn fetchEnterpriseOps;")(state,get,api,()=>{list.textContent=""},(id,kind,msg)=>{message=msg},()=>{message=""});
(async()=>{
  for (const severity of ["","MEDIUM","HIGH","CRITICAL","LOW"]) {
    calls=[];
    filter.value=severity;
    await run();
    const level=severity==="MEDIUM"?"WARNING":severity;
    assert.deepEqual(calls.filter(p=>p.includes("notifications")),severity==="LOW"?[]:["/v2/ops/notifications"+(level?"?severity="+level:"")]);
    assert.deepEqual(state.opsIncidents,["incident:/v2/ops/incidents"+(severity?"?severity="+severity:"")]);
    if (severity !== "LOW") {
      const expected = "/v2/ops/notifications" + (level ? "?severity=" + level : "");
      assert.deepEqual(state.opsNotifications, ["notification:" + expected]);
    }
    if (severity==="LOW") {
      assert.deepEqual(state.opsNotifications,[]);
      assert.match(list.textContent,/severity/);
    }
  }
  filter.value="HIGH";
  for (const type of ["http","network"]) {
    failure="";
    await run();
    assert.equal(message,"");
    assert.deepEqual(state.opsNotifications, ["notification:/v2/ops/notifications?severity=HIGH"]);
    failure=type;
    await run();
    assert.match(message,/notifications/);
    assert.deepEqual(state.opsNotifications,[]);
    assert.equal(state.opsIncidents.length,1);
  }
  failure="slow";
  const old=run();
  filter.value="LOW";
  await run();
  release();
  await old;
  assert.equal(message,"");
  assert.deepEqual(state.opsNotifications,[]);
  console.log("Passed: severity filters, HTTP and network errors, recovery, out-of-order responses.");
})().catch(err=>{console.error(err);process.exitCode=1});
