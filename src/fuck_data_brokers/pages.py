"""The send page and the forms page: plain HTML with copy buttons, no setup needed."""

import html
import json
import urllib.parse

from . import formcheck, person, records, storage


def refresh_pages(state):
    """A page that was written once is written again whenever what it shows changes, so it never offers a letter
    that already went out, or one with details you have since changed."""
    if state.get('profile'):
        for name, write in (('send.html', write_send_page), ('forms.html', write_forms_page), ('status.html', write_status_page)):
            if (storage.home() / 'outbox' / name).exists():
                write(state)


# The copy buttons. Browsers differ: the modern clipboard can be missing or refused, so there is an older method
# behind it, and if both fail the button says so and the letter is right there to select by hand.
COPY_SCRIPT = ('<script>document.addEventListener("click",function(e){var b=e.target,v=b.getAttribute&&b.getAttribute("data-copy");if(v===null||v===undefined)return;'
               'function done(){b.textContent="Copied"}'
               'function old(){var t=document.createElement("textarea");t.value=v;t.setAttribute("readonly","");t.style.position="fixed";t.style.top="0";t.style.opacity="0";'
               'document.body.appendChild(t);t.select();var ok=false;try{ok=document.execCommand("copy")}catch(x){}document.body.removeChild(t);'
               'if(ok)done();else b.textContent="Could not copy. Select the text below."}'
               'if(navigator.clipboard&&navigator.clipboard.writeText)navigator.clipboard.writeText(v).then(done,old);else old();});</script>')


def gmail_link(to, subject, body):
    return 'https://mail.google.com/mail/?view=cm&fs=1&to=' + urllib.parse.quote(to) + '&su=' + urllib.parse.quote(subject) + '&body=' + urllib.parse.quote(body)


def write_send_page(state):
    """One page with every unsent email: a button that opens it in your mail program, and copy buttons if that fails.
    Free, works with any mailbox, needs no password and no setup."""
    cards, e, items = [], html.escape, records.unsent(state)
    follow_ups = [item['ref'] for item in items if item['label'] != 'request']
    for item in items:
        to, subject, body = item['to'], item['subject'], item['body']
        if state.get('simplelogin'):
            cards.append('<section><h2>' + e(item['broker']) + ' <small>' + e(item['ref']) + '</small></h2>'
                         '<p>Use <code>send</code> for SimpleLogin. Opening a draft manually sends directly to the broker.</p>'
                         '<p>' + e(subject) + '</p><pre>' + e(body) + '</pre></section>')
            continue
        link, paste = mail_link(to, subject, body)
        # A mail link cannot choose the From address, and the letter says which one it is written from
        sender = person.for_broker(state['profile'], state['brokers'][state['requests'][item['ref']]['broker']])['email']
        own = '' if sender == state['profile']['email'] else '<p><b>From:</b> ' + e(sender) + ' <button data-copy="' + e(sender) + '">Copy from address</button></p>'
        kind = '' if item['label'] == 'request' else ' <small>' + e(records.mail_label(item['label'])) + '</small>'
        # Several emails for one request: REF:LABEL is what sent and skip take for this one.
        name = item['ref'] + (':' + item['label'] if follow_ups.count(item['ref']) > 1 and item['label'] != 'request' else '')
        cards.append('<section><h2>' + e(item['broker']) + ' <small>' + e(name) + '</small>' + kind + '</h2>'
                     + own + '<p><a class="go" href="' + e(link) + '">Open in my mail app</a> '
                     '<a class="go" href="' + e(gmail_link(to, subject, body)) + '" target="_blank" rel="noopener">Open in Gmail</a></p>'
                     + ('<p><strong>This letter is too long for some mail apps to open in one go.</strong> If it opens empty, press Copy letter and paste it in.</p>' if paste else '') +
                     '<p>Or copy and paste: <button data-copy="' + e(to) + '">Copy address</button> <button data-copy="' + e(subject) + '">Copy subject</button> '
                     '<button data-copy="' + e(body) + '">Copy letter</button></p><pre>' + e(body) + '</pre></section>')
    heading = 'letter' + 's' * (len(cards) != 1) + ' to send'
    if state.get('simplelogin'):
        return write_page('send.html', 'Letters to send', heading, 'SimpleLogin is on. Review these letters, then run <code>send</code>.', cards)
    return write_page('send.html', 'Letters to send', heading, 'Each button opens a ready letter in your own email. Press send, then come back for the next one. '
                      'If "Open in my mail app" does nothing, use the copy buttons and paste the letter into the mail you use in your browser. '
                      'When you are done, run <code>sent all</code> so the clock starts (in the menu: &quot;' + MENU_SEND + '&quot;, then yes). To leave one out, run <code>skip</code> with its reference first.', cards)


PAGE = ('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>%s</title>'
        '<style>html{background:#fff;color-scheme:light}body{background:#fff;color:#000;font:16px/1.5 system-ui,sans-serif;max-width:46rem;margin:2rem auto;padding:0 1rem}section{border-top:2px solid #000;padding:1rem 0}'
        'pre{white-space:pre-wrap;background:#f4f4f4;padding:1rem}small{font-weight:400;color:#555}.go,button{display:inline-block;margin:.2rem .3rem .2rem 0;padding:.5rem .8rem;'
        'border:2px solid #000;background:#fff;color:#000;text-decoration:none;font:inherit;cursor:pointer}.go{background:#000;color:#fff}</style><h1>%d %s</h1><p>%s</p>%s')


def write_page(name, title, heading, intro, cards):
    if storage.codec:
        return ''
    path = storage.outbox(name)
    with storage.private_output(path) as page:
        page.write((PAGE % (title, len(cards), heading, intro, ''.join(cards)) + COPY_SCRIPT).encode('utf-8'))
    return str(path)


def mailto(to, subject, body):
    return 'mailto:' + urllib.parse.quote(to) + '?subject=' + urllib.parse.quote(subject) + '&body=' + urllib.parse.quote(body)


MAILTO_LIMIT = 1900  # some mail programs cut a longer link short, and a letter cut in half is worse than none
# The menu step that records what you sent from these pages; someone in the menu cannot type "sent" (issue #96).
MENU_SEND = 'Send reviewed letters by email'


def mail_link(to, subject, body):
    """The link behind "Open in my mail app". Returns it and whether the letter has to be pasted in by hand."""
    full = mailto(to, subject, body)
    if len(full) <= MAILTO_LIMIT:
        return full, False
    return 'mailto:' + urllib.parse.quote(to) + '?subject=' + urllib.parse.quote(subject), True


# The "Fill with my details" bookmark. It runs in your own browser, on a form you opened, and only when you click it: it puts
# your name, email, phone and place into the boxes whose labels ask for them, outlines each one, and leaves every other
# box alone. It never ticks a choice, never presses submit and never touches a CAPTCHA. It does not submit forms; the page may read the values immediately.
FILL_SCRIPT = ('(function(d){var host=location.hostname.toLowerCase(),phone="",n=0,k;'
               'for(k in d.phones){if(host===k||host.slice(-k.length-1)==="."+k){phone=d.phones[k]}}'
               'function words(e){var t=[e.name,e.id,e.placeholder,e.getAttribute("aria-label"),e.getAttribute("autocomplete")],i;'
               'if(e.labels){for(i=0;i<e.labels.length;i++){t.push(e.labels[i].textContent)}}return t.join(" ").toLowerCase()}'
               'function pick(e){var a=(e.getAttribute("autocomplete")||"").toLowerCase(),w=words(e);'
               'if(/passport|licen[cs]e|social.?security|\\bssn\\b|\\bsin\\b|birth|\\bdob\\b|account.?(?:number|no\\b|#)|password|\\bpin\\b|card|credit|user.?name|login|company|business|organi[sz]ation|employer/.test(w))return "";'
               'if(e.type==="email"||a==="email"||/e-?mail/.test(w))return d.email;'
               'if(e.type==="tel"||/^tel/.test(a)||/phone|mobile|cell/.test(w))return phone;'
               'if(/zip|postal|post.?code|street|address/.test(w))return "";'
               'if(a==="given-name"||/first.?name|given.?name|fname/.test(w))return d.first;'
               'if(a==="family-name"||/last.?name|surname|family.?name|lname/.test(w))return d.last;'
               'if(a==="address-level2"||/\\bcity\\b|\\btown\\b/.test(w))return d.city;'
               'if(a==="address-level1"||/province|\\bstate\\b|region/.test(w))return d.region;'
               'if(a==="country-name"||/country/.test(w))return d.country;'
               'if(a==="name"||/name/.test(w))return d.name;return ""}'
               'function put(e,v){var s=Object.getOwnPropertyDescriptor(Object.getPrototypeOf(e),"value");if(s&&s.set){s.set.call(e,v)}else{e.value=v}'
               'e.dispatchEvent(new Event("input",{bubbles:true}));e.dispatchEvent(new Event("change",{bubbles:true}));e.style.outline="3px solid #000";n++}'
               'document.querySelectorAll("input,textarea").forEach(function(e){var t=(e.type||"").toLowerCase(),v;'
               'if(e.disabled||e.readOnly||e.value||["hidden","password","file","checkbox","radio","submit","button","image","reset","search"].indexOf(t)>=0||!e.getClientRects().length)return;'
               'v=pick(e);if(v){put(e,v)}});'
               'alert(n?n+" boxes filled with your details and outlined. Check each one, fill in the rest yourself, do any CAPTCHA and submit it yourself.":'
               '"No box on this page matched your details. Copy them from your forms page.")})(%s)')


def fill_link(state):
    """The bookmark's address: the script with your details in it. A phone number goes only to its own carrier's site."""
    if storage.codec:
        return ''
    profile = person.need_profile(state)
    words = profile['name'].split()
    phones = {formcheck.registered_domain(urllib.parse.urlsplit(state['brokers'][key].get('website', '')).hostname or ''): mine['phone']
              for key, mine in (state.get('telecom') or {}).items() if mine.get('phone') and key in state.get('brokers', {})}
    details = {'name': profile['name'], 'first': ' '.join(words[:-1]) or profile['name'], 'last': words[-1] if len(words) > 1 else '',
               'email': person.lookup_emails(profile)[0], 'city': profile.get('city', ''), 'region': profile.get('region', ''), 'country': profile.get('country', ''),
               'phones': {domain: phone for domain, phone in phones.items() if domain}}
    return 'javascript:' + urllib.parse.quote(FILL_SCRIPT % json.dumps(details), safe='')


FILL_HELP = ('<p><a class="go" href="%s">Fill with my details</a> Drag this button to your bookmarks bar once. On a form you opened from this page, '
             'click the bookmark: it puts your name, email, phone and place into the boxes that ask for them and outlines each one. '
             'It never ticks a choice and never presses submit. Check every box, then do the rest yourself. '
             'The page can collect fields before submission. Use only a verified privacy form you trust. The bookmark holds personal details, including phone numbers, in clear text: do not sync or share it; delete it when done.</p>')


def write_forms_page(state):
    if storage.codec:
        return ''  # Never build plaintext bookmarklets or form sheets in Privacy Desk.
    from . import telecom  # it reads the lists, and storage, which they need, imports this module
    profile, cards, e = person.need_profile(state), [], html.escape
    location_buttons = ''.join('<button data-copy="' + e(profile[key]) + '">Copy ' + label + '</button> '
                               for key, label in (('city', 'locality'), ('region', 'region'), ('country', 'country or territory'))
                               if profile.get(key))
    for request in state['requests'].values():
        if not records.form_waiting(request):
            continue
        broker = state['brokers'][request['broker']]
        kind = ' <small>reminder</small>' if request.get('reminded') else ''
        note, hold = formcheck.saved_check(state, request)
        if hold:
            cards.append('<section><h2>' + e(broker['name']) + ' <small>' + e(request['ref']) + '</small>' + kind + '</h2>'
                         '<p>' + e(note) + '</p><p><a href="' + e(formcheck.request_form(state, request)) +
                         '" target="_blank" rel="noopener noreferrer">Inspect the page</a></p></section>')
            continue
        needs = telecom.form_needs(request['broker'])
        phone = (state.get('telecom') or {}).get(request['broker'], {}).get('phone', '')
        cards.append('<section><h2>' + e(broker['name']) + ' <small>' + e(request['ref']) + '</small>' + kind + '</h2>'
                     '<p><a class="go" href="' + e(formcheck.request_form(state, request)) + '" target="_blank" rel="noopener noreferrer">Open their form</a></p>'
                     + ('<p><b>What it asks:</b> ' + e(note) + '</p>' if note else '') + ('<p><b>It needs:</b> ' + e(needs) + '.</p>' if needs else '') +
                     '<p>Paste as needed: <button data-copy="' + e(profile['name']) + '">Copy name</button> '
                     + ''.join('<button data-copy="' + e(address) + '">Copy ' + 'other ' * bool(n) + 'email</button> ' for n, address in enumerate(person.lookup_emails(profile)))
                     + location_buttons + ('<button data-copy="' + e(phone) + '">Copy phone</button> ' if phone else '') + '<button data-copy="' + e(request['body']) + '">Copy request text</button></p>'
                     '<pre>' + e(request['body']) + '</pre></section>')
    return write_page('forms.html', 'Forms to fill in', ('broker that hides' if len(cards) == 1 else 'brokers that hide') + ' behind a form', FILL_HELP % e(fill_link(state)) * bool(cards) + 'First confirm the page takes privacy requests. Avoid signup and trial forms. Check each step before entering personal details. '
                      'Choose "delete" and "do not sell or share" where offered. Give them only what is on this page. If you proceed, do their CAPTCHA and submit the request yourself. '
                      'If a form demands a photo of your ID, close the tab '
                      'and run <code>noid</code> with that reference: the request carries on without the form. '
                      'For a broken form or verification link, run <code>formproblem REF broken</code>. To decline other required personal details, run '
                      '<code>formproblem REF details</code>. Replace REF with the reference beside the broker. '
                      'When you are done, run <code>sent</code> with the references you submitted (in the menu: &quot;' + MENU_SEND + '&quot;, then yes).', cards)


# Type to narrow the table to the rows that contain the words, in any column.
FILTER_SCRIPT = ('<script>document.getElementById("q").addEventListener("input",function(){var w=this.value.toLowerCase();'
                 'document.querySelectorAll("tbody tr").forEach(function(r){r.hidden=r.textContent.toLowerCase().indexOf(w)<0})});</script>')


def write_status_page(state, hide=False):
    """Every request on one page: what "list" shows, with the totals and the last thing that happened, to read in a
    browser instead of a terminal. With hide it carries no company, number or note, so it can be shared."""
    if storage.codec:
        return ''
    from . import tracker  # tracker imports this module
    e, rows = html.escape, tracker.listing(state, hide=hide, size=len(state['requests']) or 1)['rows']
    totals = {}
    for row in rows:
        totals[row['state']] = totals.get(row['state'], 0) + 1
    last = lambda ref: '' if hide else ((state['requests'][ref].get('log') or [''])[-1])
    body = ''.join('<tr><td>' + e(r['company']) + ('<br><small>' + e(r['shared']) + '</small>' if r['shared'] and not hide else '')
                   + '</td><td>' + e(r['state']) + '</td><td>' + e(r['sent'] or 'not sent') + '</td><td>' + e(r['theirs'])
                   + '</td><td><code>' + e(r['ref']) + '</code></td><td>' + e(last(r['ref'])) + '</td></tr>' for r in rows)
    table = ('<p>' + ' · '.join(e(k) + ': ' + str(n) for k, n in sorted(totals.items(), key=lambda t: -t[1])) + '</p>'
             '<p><input id="q" type="search" placeholder="Filter" aria-label="Filter the requests"></p>'
             '<table><thead><tr><th>Company</th><th>Where it stands</th><th>Sent</th><th>Their number</th><th>Reference</th><th>Last note</th></tr></thead>'
             '<tbody>' + body + '</tbody></table>'
             '<style>body{max-width:none}table{border-collapse:collapse;width:100%}th,td{text-align:left;vertical-align:top;padding:.3rem .5rem;border-bottom:1px solid #ccc}'
             'th{position:sticky;top:0;background:#fff}</style>' + FILTER_SCRIPT)
    # A page to share is its own file and never refreshed: refreshing it in place would put the companies back in.
    path = storage.outbox('status-shared.html' if hide else 'status.html')
    with storage.private_output(path) as page:
        page.write((PAGE % ('Where your requests stand', len(rows), 'request' + 's' * (len(rows) != 1),
                            'Companies, their numbers and notes are left out, to share it. Run <code>list --html --hide</code> again to bring it up to date.' if hide
                            else 'It is brought up to date whenever the tool changes what it shows, or with <code>list --html</code>.', table)).encode('utf-8'))
    return str(path)
