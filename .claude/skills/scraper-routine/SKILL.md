---
name: scraper-routine
description: Use when Carter says "run the routine". Pull, work the TNS To Remove / To Add / To Fix lists, push, and report. Manual only; never schedule it.
---

# The scraper routine

Daily upkeep for the scrapeV3.2 press-release scraper. Work in E:\Coding-Projects\scrapeV3.2 and stay inside it. Read its CLAUDE.md first and follow it. Run Python with `.venv/Scripts/python.exe` (the plain `python` lacks seleniumbase). Pass `--headless` on every build and scrape. Never run `scrape.py --production`. Use the repo's other skills: `integrate-sites` for new sites, `manual-recipe` for a recipe that must be hand-written.

Run it only when Carter asks. Never put it on a schedule or re-enable the old scheduled task.

## Progress
Keep `routine-progress.log` in the repo root current so Carter can watch the run (git ignores *.log). At the start, append a blank line and `=== Run <YYYY-MM-DD HH:MM> ===`. Each time you start a step or a new piece of work, append one line: `HH:MM  [n/6 Step]  what you are doing now, in plain words`, for example `08:41  [3/6 To Add]  building recipes for 38 sites`. Also append a line for each site removed, rejected, held or added. At the end append `HH:MM  [done]  added X, removed Y, held Z, pushed <version or no>`. If the run stops early, append `HH:MM  [stopped]  <why>`.

Give Carter a short chat update at each key point of a long step.

## Hard rules
- TNS admin is https://coder.targetednews.com. Use it in the built-in browser pane, never Chrome, and never try to get around Chrome's query-string filter. Only Carter logs in. If a page shows the login form or "No sessid passed", stop the whole run, log `[stopped]`, show the browser pane, and tell Carter "TNS is logged out". Never type a username or password. Go on only after he says "logged in".
- TNS can log out mid-run, even with the keepalive running. Check every TNS reply for the login page and stop the loop on the first one. After Carter logs back in, redo the steps that got the login page.
- Keep TNS alive: once the login is confirmed, run the keepalive (see TNS helpers) in the TNS tab. Do every TNS step from that tab with fetch and hidden iframes so it never leaves its page, which would stop the timer. If the page reloads or the pane reopens, check the login again and redefine the helpers.
- Never get past bot checks or captchas, and never disguise the browser.
- Before every TNS change, append one line to `routine.log` in the repo root (git ignores *.log): date, a_id, old group, action. Before every `--remove`, also back the site up (see Backup).
- Never run `build_recipes.py --remove` while a build is running. A scrape can run beside a build, because scrape.py opens recipes.db read-only.
- Never delete MySQL rows. Name leftover press_release rows instead.
- "Remove a site" means all three: back it up and run `build_recipes.py --id <ids> --remove --headless`; mark it removed on the monitor when it has a "Mark removed" button; move it to group 5698 "Removed M by CarCam".
- Judge a site's group from TNS, never from the local MySQL agencies table, whose group names are stale.
- If a To Remove or To Fix site now sits in a non-M group, a person moved it there. Leave it alone and name it in the report.
- Contact blocks stay in the body wherever the release puts them. Never strip them, flag them or move them to contact_info.
- Stop only the processes you started.

## TNS how-to
- Monitor overview: /scrape_monitor.php. To Remove is /scrape_monitor.php?view=sites&state=benched. To Add is /scrape_monitor.php?view=toadd. One site: /scrape_monitor.php?view=site&a_id=X.
- Groups: 5178 = M-New, 5698 = Removed M by CarCam. The server only runs sites that are on test-sites.csv and in a group whose name starts with "M-".
- To Remove: an unmarked row has `button[data-do=removed]`. Marking it removed is a POST to /scrape_flag.php with `do=removed`; the answer must have `"ok":true` and `"done":true`.
- To Add: an unmarked row has `button.sm_rm[data-do="added"]`. Cells: [0] a_id, [1] name, [3] link, [4] who queued it. Take the link from the cell's `<a>` href, not its text.
- Mark added: POST /scrape_flag.php with `do=added&list=add`. The answer must have `"ok":true`. TNS moves the site to M-New itself; read the group after and move it only if it did not.
- Reject: POST /scrape_flag.php with `do=reject&list=add`. The answer must have `"ok":true` and `"rejected":true`. The row then moves to the Rejected section. Never click Confirm: that is for another person.
- Every POST to /scrape_flag.php carries the header `X-Requested-With: XMLHttpRequest` and the form field `a_id=X`.
- Move a group: load /agencies_form.php?action=Update&a_id=X in a hidden iframe, read the current group from select[name=ug_id] and log it, set the select to the new group id, check the selected option text reads the right group name, click input[type=submit][value=Update], then reload the form and confirm the group stuck. Run moves one at a time, async, and poll for completion.
- Marked sites stay listed until the server pulls a push. Rejected sites sit in the Rejected section. Sites removed earlier stay listed, unmarked, in group 5698.

### TNS helpers
Run once in the TNS tab after each login or page load. Long loops run in the background, push results to a window array, and get polled. Return short summaries only; a big result overflows the tool.

```js
clearInterval(window.__ka); window.__ka = setInterval(() => fetch('/scrape_monitor.php', {credentials:'include', cache:'no-store'}), 4*60*1000);
window.__out = t => /No sessid passed|name="password"/i.test(t);
window.__grp = async a => { const t = await (await fetch('/agencies_form.php?action=Update&a_id='+a, {credentials:'include', cache:'no-store'})).text(); if (__out(t)) return 'LOGGEDOUT'; const d = new DOMParser().parseFromString(t,'text/html'); const s = d.querySelector('select[name=ug_id]'); if (!s) return 'NOFORM'; const o = s.querySelector('option[selected]') || s.options[s.selectedIndex]; return o ? (o.value+' '+o.textContent.trim()) : 'NOSEL'; };
window.__flag = async (a, body) => { const r = await fetch('/scrape_flag.php', {method:'POST', credentials:'include', headers:{'X-Requested-With':'XMLHttpRequest','Content-Type':'application/x-www-form-urlencoded'}, body:'a_id='+a+'&'+body}); return await r.text(); };
window.__move = (a, ug, name) => new Promise(res => { const f = document.createElement('iframe'); f.style.display='none'; let step = 0; f.onload = async () => { try { const d = f.contentDocument; if (__out(d.documentElement.outerHTML)) { f.remove(); return res('LOGGEDOUT'); } if (step === 0) { step = 1; const s = d.querySelector('select[name=ug_id]'); if (!s) { f.remove(); return res('NOFORM'); } s.value = String(ug); const txt = s.options[s.selectedIndex] ? s.options[s.selectedIndex].textContent.trim() : ''; if (s.value !== String(ug) || !txt.includes(name)) { f.remove(); return res('BADOPT '+txt); } d.querySelector('input[type=submit][value=Update]').click(); } else { f.remove(); const g = await __grp(a); res(g.startsWith(String(ug)+' ') ? 'OK '+g : 'NOSTICK '+g); } } catch (e) { f.remove(); res('ERR '+e); } }; f.src = '/agencies_form.php?action=Update&a_id='+a; document.body.appendChild(f); });
```

Use them like `await __flag(a, 'do=reject&list=add')` then `await __move(a, 5698, 'Removed M by CarCam')`. Wait 600 ms between flag calls. Stop a loop as soon as a reply is the login page.

### Backup
Run from the repo root with the ids as arguments, before every `--remove`. It appends each site's test-sites.csv row, strip.csv rows and recipe JSON to routine.log, so a site can be restored by pasting. keywords.csv has no per-site rows.

```python
import sqlite3, sys
ids = sys.argv[1:]
db = sqlite3.connect("recipes.db")
csvl = open("test-sites.csv", encoding="utf-8").read().splitlines()
strip = open("strip.csv", encoding="utf-8").read().splitlines()
with open("routine.log", "a", encoding="utf-8") as log:
    for a in ids:
        log.write("BACKUP %s\n" % a)
        for line in csvl:
            if line.startswith(a + ","): log.write("  test-sites.csv: %s\n" % line)
        for line in strip:
            if line.startswith(a + ","): log.write("  strip.csv: %s\n" % line)
        r = db.execute("SELECT json FROM recipe WHERE a_id = ?", (int(a),)).fetchone()
        log.write("  recipe: %s\n" % (r[0] if r else "none"))
print("backed up", len(ids))
```

### Files
test-sites.csv, strip.csv and the .py files use CRLF line endings. Append to the csv files with `sed 's/$/\r/'`. Edit scraper/config.py with binary-safe Python (read bytes, replace, write bytes); `sed -i` strips the CRLF.

## 1. Pull
Run `git status --short`. If tracked files have uncommitted changes, stop and report; never stash or discard them. Otherwise `git pull --ff-only origin main`; if it fails, stop and report. Then open the TNS tab and check the login.

## 2. To Remove
Open the To Remove list. Skip sites already marked removed, and sites already in group 5698 that are no longer in test-sites.csv (handled before).
- "Sent by <name>": a person asked for it. Remove the site without checking it. If it sits in a staff group, keep that group: mark it removed but don't move it.
- "Failed N runs in a row" (the system marked it): run `scrape.py --headless --id <ids> --days 300 --max-articles 3`. Working = at least one article parsed (stored or duplicate). Remove it either way: if working, the server is failing on it (why: works here but failing on the server); if not working, it fails here too (why: failed here). Don't try to fix the recipe. If the site has no recipe or isn't in test-sites.csv, hold it and report.

## 3. To Add
Open To Add. Work only on sites that are not yet marked (data-do="added"), not already rejected (in the Rejected section), not in group 5698, not already in test-sites.csv, and not listed as `HELD <a_id>` in routine.log from an earlier run (old `no lede locally` holds don't count). At most 45 per run, top of the list first; leave the rest for the next run and say how many are waiting.

First pass, before building:
- Reject on the address alone: a search-results page (a `/search` path or search, filter or paging parameters in the link), a url with a year in it that will go stale, a blog search page.
- Never hold or reject a site for having no lede here. The local agencies table is old; always assume TNS has the lede. Build and test the site like any other: a test run without a lede uses placeholder text.

Then run the integrate-sites skill on the rest: append to test-sites.csv, build, scrape with `--days 300 --max-articles 3`, run check_output.py, and read the bodies (start and end of each). The usual cleanup with strip.csv / keywords.csv and hand recipes is fine; verify each rule by replaying it against the stored bodies. Then put each site in exactly one bucket:
- Clean: articles stored, the article's own headline, the right date, body starts at the first real paragraph, no junk left. Keep it in the program, mark it added, check it landed in M-New (5178).
- Does not work: the build failed, or it hits a design limit (bot check, page renders nothing, no article list, PDFs, login or paywall, no date anywhere, most posts under 100 words, every post is wire copy the skip rules drop, junk no rule can remove). Reject it: remove it from the program, reject it on To Add, move it to 5698, don't mark it added.
- Anything else odd, even a slight problem: reject it the same way. Don't argue for adding it. Examples: dates look wrong or a post is dated ahead, mixed content (podcasts, blogs, case studies, events, newsletters, insights), another story's teaser or headline in the body, the same wrong body on every article, headlines cut short or in all capitals, junk at the start or a long tail no rule removes, a listing showing only one or two posts, a url with a year in it, not in English, the address goes to the homepage, releases from other companies, anything that seems sketchy.
- HOLD only a site you could not check at all (for example its link can't be read). Back it up if it is in the program, take it out of test-sites.csv and recipes.db, leave TNS untouched, and write `HELD <a_id> <problem>` in routine.log.

If a build dies part way (exit code 4 after a page timeout), the recipes it saved stay. Rebuild only the sites that still have no recipe.

## 4. To Fix
On the overview, read the To do table with `$('#todo_table').DataTable().rows().nodes().toArray()` (the table only draws 25 rows) and keep rows with a cell reading "To Fix". These sites keep running but every run says "Nothing new". Skip sites handled above. At most 30 per run, top of the list first; say how many are waiting.

For each, note "Newest article" on its site page (the `table.sm` whose header has "Newest article"), and the day the site joined test-sites.csv: `git log --reverse --format=%ad --date=short -G"^<a_id>," -- test-sites.csv | head -1`. Then run them here with the scrape.py command above and look at the newest content_date read. When a site shows only duplicates, read its newest content_date from the local press_release table.
- Here reads an article dated after both TNS's newest article and the day the site joined: the server is missing posts, likely blocked. Remove the site.
- The only newer post is dated today: leave it alone. The server may not have run since it went up.
- Anything older, or duplicates only: the site is just quiet. The server only looks back 3 days, so a post from before the site joined was never going to load. Leave it alone.
- Posts found but every one dropped as under 100 words: leave it alone and name it in the report.
- Here reads nothing at all (parsed 0, no duplicates): HOLD it and report it. Don't remove it, don't fix it.

## 5. Push
If nothing in the repo changed, skip this step. Otherwise run `.venv/Scripts/python.exe -m pytest -q`; if any test fails, don't push, and report the output. Add 1 to the last number of VERSION and set VERSION_DATE to today (MM/DD/YYYY) in scraper/config.py. Commit only the files this run changed, with the message `<new version>: daily routine - add X, remove Y, hold Z`, then a blank line, then the Co-Authored-By line this session gives. Run `git push origin main` and check origin/main matches.

## 6. Report
Append the report to routine.log as a `=== REPORT <date> (<version>) ===` block and end the run with it as the final message. Answer first, short sentences, plain words, at most 3 sentences per paragraph. Use these sections and drop empty ones:
- Removed: table a_id | site | why (person asked / failed here / works here but failing on the server).
- Added: count and ids, plus any strip.csv or recipe fix and why.
- Rejected: table a_id | site | limit hit.
- Held: table a_id | site | problem. Show new today and still held from earlier.
- To Fix: how many checked, anything removed or held, and how many are waiting.
- Leftovers: rejected or removed sites that left test rows in MySQL (not deleted).
- Pushed: the version, or why not.
- Stopped: anything that ended the run early.
