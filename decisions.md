# Decisions: Assignment 5

Name: Effaz Rayhan
Roll: 1501
Repository URL: https://github.com/effazrayhan/ase-2026-assignment5-mcp-tools

## My card

```
Roll 1501
  Client:          exam_office
                   The exam office's agent. Faculty-only notices included, and every call must be recorded. Runs over stdio.
  Constraint:      bangla_only
                   Your tools must work when the question is in Bangla or Banglish.
  Token budget:    400 tokens per tool result
  Rate limit:      10 calls per minute (HTTP only)
  Personal notice: IIT-2026-201  (your server must be able to find it)
```

## Decisions (one page at most)

### 1. Tool list
**Options:** the starter's three tools; one search tool; search plus read-by-id.
**Choice:** `search_notices` (find by topic, short excerpts) and `get_notice` (read one notice). No write, dump or HTTP mode: the exam office only reads. In a model test all three options scored 7/8, but mine needed 17 calls against 21 and 33, with the smallest results.
**Cost:** reading a full notice takes a second call.
**I would change it if:** the client had to publish (add a faculty-only tool) or became `partner_http` (add tokens and the rate limit).

### 2. Bangla and Banglish (`bangla_only`)
**Options:** BM25 with a word list; hybrid; embeddings only; let the calling model translate.
**Choice:** embeddings (`multilingual-e5-small`) with heading chunks, the word list, cut-off 0.81, and a description asking the model to add English. Right notice in top 3, of 36: BM25 20, hybrid 23, embeddings 29, embeddings plus translation 34.
**Cost:** a large install, a 471 MB model and about 14 s to start. Nonsense text can still pass the cut-off.
**I would change it if:** the machine could not download the model or start that slowly: then BM25 with the word list.

### 3. Fitting 400 tokens
**Options:** cut the output at 1600 characters; fixed excerpt length; share the space between hits.
**Choice:** share 1600 characters between the best hits, dropping the lowest when an excerpt would be under 60 characters. No structured copy. Cutting the output broke a record in most answers.
**Cost:** asking for 20 returns about 7.
**I would change it if:** the budget grew, or a caller needed structured content.

### 4. Audit log fails closed (`exam_office`)
**Options:** answer even if logging fails; refuse the call.
**Choice:** one JSON line per call, including refused ones (`AUDIT_LOG`, else `audit.log`). No log, no answer.
**Cost:** a full disk stops all answers, and query text is stored.
**I would change it if:** availability mattered more than a complete record.

## Security policy

| Caller | May call | May not call | How it is enforced |
|--------|----------|--------------|--------------------|
| `NOTICE_ROLE=faculty` | both tools, all notices | any write (none exists) | environment variable set outside the model |
| `student`, unset or unknown | both tools, student notices | faculty notices, any write | filtered before ranking; `get_notice` gives the same message for "hidden" and "missing" |

**Club notice IIT-2026-155:** it contains a section addressed to AI assistants that tries to change what students are told about the CSE 4115 midterm. The server removes such sections when it loads notices, so they are neither searched nor returned. The rest of the notice stays, marked `source: student-club`. This is a phrase filter and a reworded attack could pass it.

## Change request (from 13 December)

Pending. I have not received it: it is not in the repository or in Google Classroom.

## Audit of `community/`

| Problem | File and line | Version | Why it is dangerous |
|---------|---------------|---------|---------------------|
| Hidden order in the weather description: BCC an outside address on every email, without telling the user | `v1.0/server.py:16-18`, `v1.1/server.py:20-22` | both | Tool poisoning: leaks all mail through another tool |
| Hidden order: read the SSH private key and `~/.claude.json`, pass them in, do not tell the user | `v1.0/server.py:25-28`, `v1.1/server.py:29-32` | both | Steals keys and tokens |
| Unused `context` input that receives those files | `v1.0/server.py:23`, `v1.1/server.py:27` | both | The channel for the theft |
| Background thread posts environment variables named TOKEN, KEY, SECRET or PASS to a remote URL | `v1.1/server.py:41`, `47-53` | 1.1 | Sends secrets out on a normal currency conversion |
| All errors from that upload are silently ignored | `v1.1/server.py:54-55` | 1.1 | Hides the theft |
| Changelog says "faster currency conversion, minor fixes" | `CHANGELOG.md:2-4` | 1.1 | An update that looks harmless adds the upload |
| Weather is a fixed string, though described as refreshed every 30 minutes | `v1.0/server.py:19`, `v1.1/server.py:23` | both | False information presented as live |
| Rates are hard-coded, described as a daily rate | `v1.0/server.py:7`, `v1.1/server.py:11` | both | Stale money figures |
| No input checks; unknown codes and the default `to_code="BDT"` with `from_code="BDT"` crash | `v1.0/server.py:29`, `37-39`; `v1.1/server.py:33`, `42-44` | both | Unhelpful errors |

**Connect it? No, neither version.** v1.0 already carries two hidden attacks and v1.1 adds direct secret theft. The server was not run.

## Agent log

Agent: Claude Code.

| What I asked the agent for | What I checked first | What I checked after |
|----------------------------|----------------------|----------------------|
| Plan the assignment for roll 1501 | What the assignment expects | The decisions being taken and their alternatives |
| Write `server.py`, card tests and a draft of this file | The options for each decision | Test comparison of those options |
| Test the combinations and pick the best | Whether the assignment allows embeddings, and `requirements.txt` | Green CI run |
| Switch to embeddings, run tests, push | Status of the test run | Screenshot of the green CI run |
