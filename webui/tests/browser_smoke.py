"""Browser regression test for Ubuntu runners with the preinstalled Chrome/ChromeDriver pair."""
import socket
import subprocess
import threading
import tempfile
import time
from contextlib import closing

import httpx
import uvicorn


def wait(check, timeout=12):
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        try:
            if check():
                return
        except httpx.TransportError:
            pass
        time.sleep(0.1)
    raise AssertionError("Browser or local test app did not become ready")


def exercise(test, app, auth):
    with tempfile.TemporaryDirectory() as tls, closing(socket.socket()) as sock, closing(socket.socket()) as ephemeral:
        cert, key = tls + "/cert.pem", tls + "/key.pem"
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                        "-subj", "/CN=localhost", "-keyout", key, "-out", cert],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        ephemeral.bind(("127.0.0.1", 0))
        driver_port = ephemeral.getsockname()[1]
        ephemeral.close()
        server = uvicorn.Server(uvicorn.Config(app, log_level="error", lifespan="off", ssl_certfile=cert, ssl_keyfile=key))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        driver = subprocess.Popen(["chromedriver", f"--port={driver_port}"], stdout=subprocess.DEVNULL)
        try:
            with httpx.Client(base_url=f"http://127.0.0.1:{driver_port}", trust_env=False, timeout=20) as client:
                wait(lambda: server.started and client.get("/status").is_success)
                opts = {"browserName": "chrome", "acceptInsecureCerts": True, "goog:chromeOptions": {
                    "args": ["--headless=new", "--disable-dev-shm-usage", "--disable-background-networking"]}}
                response = client.post("/session", json={"capabilities": {"alwaysMatch": opts}})
                test.assertEqual(response.status_code, 200, response.text[:500])
                session = "/session/" + response.json()["value"]["sessionId"]

                def post(path, **data):
                    answer = client.post(session + path, json=data)
                    test.assertEqual(answer.status_code, 200, answer.text[:300])
                    return answer.json()["value"]

                def js(script, *args):
                    return post("/execute/sync", script=script, args=list(args))

                def visible(selector):
                    wait(lambda: js("return !!document.querySelector(arguments[0])", selector))

                def click(selector):
                    visible(selector)
                    js("document.querySelector(arguments[0]).click()", selector)

                post("/url", url=f"https://127.0.0.1:{port}/")
                visible("#login-form")
                test.assertTrue(js("return location.pathname==='/login'"))
                for width in (1360, 390):
                    post("/window/rect", width=width, height=890)
                    test.assertTrue(js("return document.body.scrollWidth <= window.innerWidth"))
                post("/window/rect", width=1360, height=890)
                js("document.querySelector('[name=username]').value=arguments[0];"
                   "document.querySelector('[name=password]').value='incorrect'", auth[0])
                click("#login-submit")
                wait(lambda: js("return !document.querySelector('#login-error').hidden"))
                js("document.querySelector('[name=password]').value=arguments[0]", auth[1])
                click("#login-submit")
                visible('#wizard [name="name"]')
                js("document.querySelector('[name=name]').value='Example Person';"
                   "document.querySelector('[name=email]').value='person@example.org'")
                js("document.querySelector('[name=email2]').value='old@example.org, second@example.net'")
                click("#wizard [type=submit]")
                click("[data-action=no-mail]")
                visible("[name=weekly_limit]")
                js("document.querySelector('[name=weekly_limit]').value='35';"
                   "const field=document.querySelector('[name=batch_minutes]');"
                   "field.value='37';field.dispatchEvent(new Event('input',{bubbles:true}))")
                test.assertTrue(js("return document.querySelector('#week-fields').hidden"))
                click("#wizard [type=submit]")
                visible("[name=provider]")
                click("#wizard [name=enabled]")
                visible("[data-action=ai-select]")
                click("[data-action=ai-select]")
                wait(lambda: js("return document.querySelector('[name=model]').value==='qwen2.5:3b'"))
                js("const f=document.querySelector('[name=guard]'); f.value='pve';"
                   "f.dispatchEvent(new Event('change',{bubbles:true}))")
                wait(lambda: js("return document.querySelector('#resources').textContent.includes('PVE-Messdatei')"))
                click("#wizard [name=automatic]")
                test.assertTrue(js("return !!document.querySelector('[name=automatic_excerpt]').offsetWidth"))
                test.assertEqual(js("return document.querySelectorAll('.catalog-row').length"), 17)
                js("const f=document.querySelector('#catalog-filter');f.value='installed';"
                   "f.dispatchEvent(new Event('change',{bubbles:true}))")
                test.assertEqual(js("return document.querySelectorAll('.catalog-row').length"), 2)
                click("[data-action=ai-select][data-value='qwen2.5:7b']")
                test.assertEqual(js("return document.querySelector('[name=min_local_mib]').value"), "6656")
                test.assertEqual(js("return document.querySelector('[name=fallback] option:last-child').value"), "qwen2.5:3b")
                click("[name=night_only]")
                js("const f=document.querySelector('[name=context]'); f.value=12000;"
                   "f.dispatchEvent(new Event('change',{bubbles:true}))")
                click("[data-action=ai-cpu]")
                test.assertEqual(js("return document.querySelector('[name=timeout_seconds]').value"), "600")
                test.assertEqual(js("return document.querySelector('[name=context]').value"), "4096")
                test.assertEqual(js("return document.querySelector('[name=guard]').value"), "pve")
                for width in (1360, 390):
                    post("/window/rect", width=width, height=890)
                    test.assertTrue(js("return document.body.scrollWidth <= window.innerWidth"), ("ai", width))
                click("#wizard [name=enabled]")
                click("#wizard [type=submit]")
                visible("[name=activate]")
                click("#wizard [type=submit]")
                visible(".stats")
                # A portal receipt is intentionally not an automatic case mutation.
                from fuck_data_brokers import clock, storage, tracker
                from webui import cases, control
                with control.exclusive():
                    state = storage.load()
                    sent = tracker.prepare(state, 1, match="Example Reply Broker")[0]
                    tracker.mark_sent(state, [sent["ref"]])
                    cases.store_candidate(state, {"kind": "candidate", "id": "b" * 64, "at": clock.now(),
                        "domain": "example.org", "subject": "(Request ID: EXP123ABC) Your Privacy Request",
                        "external_id": "EXP123ABC", "authenticated": True,
                        "text": "Dear Example Person, your request has been successfully submitted. Request ID: EXP123ABC. Date: 20:30 UTC. https://example.org/private-link", "attachments": 0,
                        "candidates": [sent["ref"]]})
                    storage.save(state)
                test.assertTrue(js("return document.querySelector('#page').textContent.includes('37 Min.')"))
                for width in (1360, 390):
                    post("/window/rect", width=width, height=890)
                    for view in ("tasks", "approvals", "progress", "monitor", "brokers", "requests", "inbox", "review", "activity", "settings", "system", "overview"):
                        if width < 980:
                            click("#menu")
                        link = f'nav a[href="#{view}"]'
                        click(link)
                        visible(link + "[aria-current]")
                        if view == "tasks":
                            visible("#own-task")
                            if width == 1360:
                                js("document.querySelector('#own-task [name=title]').value='Example case'")
                                click("#own-task [type=submit]")
                                visible("[data-action=task-remove]")
                                click("[data-action=task-remove] + [data-action=task-defer]")
                                visible("[data-action=task-restore]")
                                click("[data-action=task-restore]")
                                visible("[data-action=task-remove] + [data-action=task-defer]")
                                click("[data-action=forms]")
                                visible("#form-text")
                                first = js("return document.querySelector('#form-text').value")
                                test.assertNotIn("person@example.org", first)
                                test.assertNotIn("Example Person", first)
                                click("#content [data-action=form-later]")
                                wait(lambda: js("return document.querySelector('#form-text')?.value !== arguments[0]", first))
                                visible("#form-text")
                                second = js("return document.querySelector('#form-text').value")
                                click("#content [data-action=form-id]")
                                wait(lambda: js("return document.querySelector('#form-text')?.value !== arguments[0]", second))
                                visible("#content [data-value=cancel]")
                                third = js("return document.querySelector('#form-text').value")
                                js("window.confirm=()=>true")
                                click("#content [data-value=cancel]")
                                wait(lambda: js("return D.rows.some(r=>r.state==='cancelled') && "
                                                "document.querySelector('#form-text').value !== arguments[0]", third))
                                js("delete window.confirm")
                                click("#close")
                        if view == "inbox" and width == 1360:
                            visible('[data-action="recover-mail"]')
                            click('[data-action="recover-mail"]')
                            visible('#recover-mail [name="subject"]')
                            click("#close")
                            visible('.unmatched-mail [data-action="unmatched"]')
                            click('.unmatched-mail [data-action="unmatched"]')
                            visible("#match-mail")
                            test.assertIn("Dear Example Person", js("return document.querySelector('#modal pre').textContent"))
                            test.assertIn("20:30 UTC", js("return document.querySelector('#modal pre').textContent"))
                            test.assertNotIn("[ZAHL]", js("return document.querySelector('#modal pre').textContent"))
                            test.assertNotIn("private-link", js("return document.querySelector('#modal pre').textContent"))
                            test.assertTrue(js("return Array.from(document.querySelectorAll('#modal a')).some(a=>a.href.startsWith('https://mail.google.com/') && a.href.includes('EXP123ABC'))"))
                            test.assertEqual(js("return document.querySelector('#match-mail [name=ref]').value"), sent["ref"])
                            click('#match-mail [name=confirm]')
                            click('#match-mail [type=submit]')
                            wait(lambda: js("return !document.querySelector('.unmatched-mail') && !document.querySelector('#modal').open"))
                            visible('[data-action="inbox-message"]')
                            click('[data-action="inbox-message"]')
                            visible('#modal pre')
                            test.assertIn("Dear Example Person", js("return document.querySelector('#modal pre').textContent"))
                            test.assertIn("EXP123ABC", js("return document.querySelector('#modal').textContent"))
                            click("#close")
                        if view == "review":
                            click("[data-action=live][data-value=status]")
                            wait(lambda: js("return document.querySelector('#live-output').textContent.includes('Verbunden')"))
                            click("[data-action=live][data-value=off]")
                            wait(lambda: js("return document.querySelector('#live-output').hidden"))
                        if view == "approvals":
                            visible("[data-action=approval-mode]")
                            test.assertTrue(js("return !!document.querySelector('[data-action=approval-run]')"))
                        if view == "progress":
                            visible("[data-action=export-counts]")
                            test.assertEqual(js("return document.querySelectorAll('.history-row:not(.legend)').length"), 8)
                        if view == "monitor":
                            visible("#watch")
                            test.assertEqual(js("return document.querySelectorAll('#watch [name=account]').length"), 3)
                            visible("#watch [name=api_key]")
                            test.assertFalse(js("return !!document.querySelector('#watch input:checked')"))
                            if width == 1360:
                                js("document.querySelector('#finding [name=domain]').value='example.org'")
                                click("#finding [type=submit]")
                                visible(".finding [data-action=resolve]")
                                click(".finding [data-action=resolve]")
                                wait(lambda: js("return !!document.querySelector('details .finding')"))
                        if view == "brokers":
                            visible("#rows tbody tr")
                            if width == 1360:
                                js("const f=document.querySelector('#filter');f.value='available';"
                                   "f.dispatchEvent(new Event('change',{bubbles:true}))")
                                click("#rows [data-action=approve]")
                                visible("#letter")
                                test.assertFalse(js("return !!document.querySelector('#letter input:checked')"))
                                click("#letter [name=alias]")
                                click("#letter [name=include_name]")
                                click("#letter [type=submit]")
                                visible("#letter-body")
                                letter = js("return document.querySelector('#letter-body').textContent")
                                test.assertIn("old@example.org", letter)
                                test.assertNotIn("second@example.net", letter)
                                test.assertIn("Example Person", letter)
                                click("[data-action=letter-confirm]")
                                wait(lambda: js("return !document.querySelector('#modal').open && "
                                                "document.querySelector('#toast').textContent.includes('Freigabe')"))

                            js("document.querySelector('#search').value='example';"
                               "document.querySelector('#search').dispatchEvent(new Event('input',{bubbles:true}))")
                        if view == "requests" and width == 1360:
                            click("[data-value=fdb_write_letters]")
                            visible("#tool")
                            js("document.querySelector('#tool [name=limit]').value='1'")
                            click("#tool button[type=submit]")
                            visible("#content [data-action=case]")
                            click("#content [data-action=case]")
                            visible("#content [data-value=mark]")
                            visible("#content [data-value=cancel]")
                            click("#close")
                        test.assertTrue(js("return document.body.scrollWidth <= window.innerWidth"), (view, width))
                click("#language")
                wait(lambda: js("return document.documentElement.lang==='en' && !!document.querySelector('.stats')"))
                test.assertIn("Data brokers", js("return document.querySelector('nav').textContent"))
                for view, title in (("tasks", "My tasks"), ("approvals", "Approve emails"), ("progress", "Progress"), ("monitor", "Exposure checks"), ("settings", "Settings")):
                    click("#menu")
                    click(f'nav a[href="#{view}"]')
                    wait(lambda: js("return document.querySelector('h1')?.textContent===arguments[0]", title))
                    test.assertTrue(js("return document.body.scrollWidth <= window.innerWidth"), ("en", view))
                click("[data-action=setup]")
                visible('#wizard [name="letter_language"]')
                test.assertIn("Profile name", js("return document.querySelector('#wizard').textContent"))
                # Change the password from the real settings UI, then sign out.
                click("#menu")
                click('nav a[href="#settings"]')
                click('[data-action="password"]')
                visible("#password-form")
                new_password = "eight" + "888"
                js("const f=document.querySelector('#password-form').elements;"
                   "f.current_password.value=arguments[0];f.new_password.value=arguments[1];"
                   "f.confirm_password.value=arguments[1]", auth[1], new_password)
                click("#password-form [type=submit]")
                wait(lambda: js("return !document.querySelector('#modal').open"))
                click('#logout')
                visible("#login-form")
                wait(lambda: js("return document.querySelector('#login-title').textContent==='Welcome back'"))
                test.assertEqual(js("return document.querySelector('#login-submit').textContent"), "Sign in")
                js("document.querySelector('[name=username]').value=arguments[0];"
                   "document.querySelector('[name=password]').value=arguments[1]", auth[0], auth[1])
                click("#login-submit")
                wait(lambda: js("return !document.querySelector('#login-error').hidden"))
                js("document.querySelector('[name=password]').value=arguments[0]", new_password)
                click("#login-submit")
                visible("#page")
                test.assertNotEqual(js("return location.pathname"), "/login")
                client.delete(session)
        finally:
            driver.terminate()
            driver.wait(timeout=10)
            server.should_exit = True
            thread.join(5)
