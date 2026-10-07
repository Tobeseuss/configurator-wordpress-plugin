"""GitHub Issues transport for cfg-agent.

A private-repo issue is used as the command queue:
  operator comments  "!job {json}"            -> agent executes
  agent comments     "!result {json}"         -> operator reads
  agent keeps ONE    "!status {...}" comment  -> edited as heartbeat

Conditional GETs (ETag) keep polling cheap; 304 responses are free.
"""
import base64
import json
import os
import time
import urllib.error
import urllib.request

JOB_PREFIX = "!job "
RESULT_PREFIX = "!result "
STATUS_PREFIX = "!status "
ACK_PREFIX = "!ack "


class GitHubError(Exception):
    pass


class GitHubQueue(object):
    ARTIFACT_TAG = "agent-artifacts"

    def __init__(self, repo, token, state_path, logger, poll_interval=5, skip_history=True):
        self.repo = repo
        self.token = token
        self.state_path = state_path
        self.log = logger
        self.poll_interval = poll_interval
        self.skip_history = bool(skip_history)  # fresh install: don't replay old !job comments
        self._me = None
        self._etags = {}  # per-path conditional GET
        self.state = {"issue": None, "last_comment_id": 0, "status_comment_id": None, "me": ""}
        self._load_state()

    # ------------------------------------------------------------- state --
    def _load_state(self):
        try:
            with open(self.state_path, "r", encoding="utf-8") as f:
                self.state.update(json.load(f))
        except (OSError, ValueError):
            pass

    def _save_state(self):
        try:
            with open(self.state_path, "w", encoding="utf-8") as f:
                json.dump(self.state, f, ensure_ascii=False, indent=1)
        except OSError as e:
            self.log.warning("state save failed: %s", e)

    # ---------------------------------------------------------------- api --
    def api(self, method, path, body=None, raw_body=None, extra_headers=None, accept_404=False, conditional=False):
        """GitHub REST call.

        conditional=True is only for lightweight comment polling (304 means no change).
        All other GETs always omit If-None-Match — a 304 must not be interpreted
        as 404 in the presence/absence logic.
        """
        url = "https://api.github.com{}".format(path)
        headers = {
            "Authorization": "Bearer {}".format(self.token),
            "Accept": "application/vnd.github+json",
            "User-Agent": "cfg-agent",
        }
        if conditional and method == "GET" and path in self._etags:
            headers["If-None-Match"] = self._etags[path]
        if extra_headers:
            headers.update(extra_headers)
        data = None
        if raw_body is not None:
            data = raw_body
        elif body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            resp = urllib.request.urlopen(req, timeout=30)
            etag = resp.headers.get("ETag")
            if etag and method == "GET" and conditional:
                self._etags[path] = etag
            payload = resp.read()
            if resp.headers.get("Content-Type", "").startswith("application/json"):
                return resp.getcode(), json.loads(payload.decode("utf-8")) if payload else {}
            return resp.getcode(), payload
        except urllib.error.HTTPError as e:
            if e.code == 304:
                return 304, None
            if e.code == 404 and accept_404:
                return 404, None
            detail = e.read(4000).decode("utf-8", "replace")
            raise GitHubError("github {} {} -> {}: {}".format(method, path, e.code, detail))
        except urllib.error.URLError as e:
            raise GitHubError("github unreachable: {}".format(e.reason))

    def me(self):
        if not self._me:
            code, data = self.api("GET", "/user")
            if code != 200:
                raise GitHubError("token check failed (HTTP {})".format(code))
            self._me = data.get("login", "")
            self.state["me"] = self._me
            self._save_state()
        return self._me

    # --------------------------------------------------------------- issue --
    def ensure_issue(self):
        if self.state.get("issue"):
            code, data = self.api("GET", "/repos/{}/issues/{}".format(self.repo, self.state["issue"]), accept_404=True)
            if code == 200 and not data.get("pull_request"):
                return self.state["issue"]
            self.log.warning("saved issue gone; re-creating queue issue")
        code, data = self.api("GET", "/repos/{}/issues?state=open&per_page=100".format(self.repo))
        if code == 200:
            for it in data:
                if it.get("title", "").startswith("[cfg-agent]"):
                    self.state["issue"] = it["number"]
                    self._save_state()
                    return it["number"]
        code, data = self.api("POST", "/repos/{}/issues".format(self.repo), body={
            "title": "[cfg-agent] queue — dev bridge (do not delete)",
            "body": "Development-bridge command queue. Commands are posted as `!job {json}` and results as `!result {json}`.\nThe agent only executes `!job` comments; keep this issue open.",
        })
        if code != 201:
            raise GitHubError("cannot create queue issue (HTTP {})".format(code))
        self.state["issue"] = data["number"]
        self._save_state()
        return data["number"]

    # -------------------------------------------------------------- polling --
    def fetch_jobs(self):
        """Return new runnable jobs [(comment_id, job_dict, by)].

        v0.7.4 fix: pages DESCENDING (newest first) until it reaches the last
        seen comment id. The old code read only page 1 ASCENDING — once the
        queue issue passed 100 comments every new job landed on page 2 and the
        agent went blind while its heartbeat stayed green (field incident on
        issue #4)."""
        issue = self.ensure_issue()
        fresh = self.state.get("last_comment_id", 0) == 0
        seen = self.state.get("last_comment_id", 0)
        max_id = seen
        jobs = []
        reached_seen = fresh  # fresh install: read everything (then maybe skip)
        for page in range(1, 6):  # up to 500 comments — plenty for a job queue
            path = "/repos/{}/issues/{}/comments?per_page=100&sort=created&direction=desc&page={}".format(
                self.repo, issue, page)
            code, data = self.api("GET", path, conditional=(page == 1))
            if code == 304:
                return []
            if code != 200 or not data:
                break
            for c in data:
                cid = c.get("id", 0)
                max_id = max(max_id, cid)
                if cid <= seen:
                    reached_seen = True
                    continue
                body = (c.get("body") or "").strip()
                login = (c.get("user") or {}).get("login", "")
                if body.startswith((RESULT_PREFIX, STATUS_PREFIX, ACK_PREFIX)):
                    continue
                # NOTE: the login check was removed — when the operator and the agent
                # share one token they are the same login; separation relies on the
                # body prefix only (the agent's own comments are always !result/!ack/!status).
                if body.startswith("!job"):
                    payload = body[4:].strip()
                    if payload.startswith("```"):
                        payload = payload.strip("`").lstrip("json\r\n").rsplit("```", 1)[0].strip()
                    try:
                        job = json.loads(payload)
                    except ValueError as e:
                        jobs.append((cid, {"id": "parse-error-{}".format(cid), "type": "__invalid__", "raw_error": str(e)}, login))
                        continue
                    jobs.append((cid, job, login))
            if reached_seen:
                break  # descending: everything older is already seen
        if fresh and self.skip_history and self.state.get("last_comment_id", 0) == 0:
            # first poll after a fresh install: do not replay the queue's historical comments
            self.log.info("first poll: skipping history up to comment %s (fresh install)", max_id)
            self.state["last_comment_id"] = max_id
            self._save_state()
            return []
        jobs.sort(key=lambda j: j[0])  # oldest-first execution order
        self.state["last_comment_id"] = max_id
        self._save_state()
        return jobs

    # ------------------------------------------------------------- posting --
    def _post_comment(self, body):
        issue = self.ensure_issue()
        code, data = self.api("POST", "/repos/{}/issues/{}/comments".format(self.repo, issue), body={"body": body})
        if code != 201:
            raise GitHubError("comment post failed (HTTP {})".format(code))
        return data.get("id")

    def post_result(self, job_id, result):
        body = RESULT_PREFIX + json.dumps(result, ensure_ascii=False)
        if len(body) <= 63000:
            self._post_comment(body)
            return
        # Too big for a comment → upload as artifact asset and reference it.
        name = "result-{}.json".format(job_id)
        try:
            url = self.upload_artifact(name, body.encode("utf-8"))
            short = dict(result)
            short["_truncated_note"] = "result too big for comment; full JSON uploaded as release asset"
            short["_artifact"] = url
            self._post_comment(RESULT_PREFIX + json.dumps(short, ensure_ascii=False))
        except GitHubError as e:
            text, _ = self._clip_json(result, 60000)
            self._post_comment(RESULT_PREFIX + text)
            self.log.warning("artifact upload failed (%s); posted clipped result", e)

    @staticmethod
    def _clip_json(result, limit):
        raw = json.dumps(result, ensure_ascii=False)
        return raw[:limit], True

    def post_ack(self, job):
        self._post_comment(ACK_PREFIX + json.dumps({
            "id": job.get("id"), "type": job.get("type"), "agent": self.state.get("me", ""),
            "host": os.environ.get("COMPUTERNAME") or os.uname().nodename if os.name != "nt" else os.environ.get("COMPUTERNAME", ""),
        }, ensure_ascii=False))

    def post_job_error(self, job_id, comment_id, error):
        self._post_comment(RESULT_PREFIX + json.dumps({
            "id": job_id, "ok": False, "error": error, "comment": comment_id,
        }, ensure_ascii=False))

    def update_status(self, status):
        body = STATUS_PREFIX + json.dumps(status, ensure_ascii=False)
        cid = self.state.get("status_comment_id")
        if cid:
            code, _ = self.api("PATCH", "/repos/{}/issues/comments/{}".format(self.repo, cid), body={"body": body})
            if code == 200:
                return
        cid = self._post_comment(body)
        self.state["status_comment_id"] = cid
        self._save_state()

    # ------------------------------------------------------------ artifacts --
    def upload_artifact(self, name, data_bytes):
        """Upload bytes as an asset of the rolling pre-release 'agent-artifacts'."""
        code, rel = self.api("GET", "/repos/{}/releases/tags/{}".format(self.repo, self.ARTIFACT_TAG), accept_404=True)
        if code == 404:
            code, rel = self.api("POST", "/repos/{}/releases".format(self.repo), body={
                "tag_name": self.ARTIFACT_TAG, "target_commitish": "main",
                "name": "cfg-agent artifacts", "body": "Large agent outputs (files too big for a comment).",
                "draft": False, "prerelease": True,
            })
            if code != 201:
                raise GitHubError("cannot create artifacts release (HTTP {})".format(code))
        upload_url = (rel.get("upload_url") or "").split("{")[0]
        if not upload_url:
            raise GitHubError("no upload_url on artifacts release")
        safe_name = re_name(name)
        upload_url += "?name={}".format(safe_name)
        req = urllib.request.Request(upload_url, data=data_bytes, method="POST", headers={
            "Authorization": "Bearer {}".format(self.token),
            "Content-Type": "application/octet-stream",
            "User-Agent": "cfg-agent",
        })
        resp = urllib.request.urlopen(req, timeout=120)
        payload = json.loads(resp.read().decode("utf-8"))
        return payload.get("browser_download_url", safe_name)


def re_name(name):
    import re
    return re.sub(r"[^A-Za-z0-9._\-]", "_", str(name)) or "artifact.bin"
