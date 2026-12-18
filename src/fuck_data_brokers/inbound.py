"""Reading replies straight from your own mailbox, read-only, with the same app password as sending."""

import base64
import email
import email.policy
import hashlib
import imaplib
import os
import re
import socket
import ssl
import time

from . import addresses, clock, cloudmail, errors, mailsettings, mailtext, outbound, person, replies


reading_server = mailsettings.reading_server


def imap_host(profile):  # the reading server is the sending server's twin: smtp.example.com, imap.example.com
    outbound.check_sign_in(profile)
    host = mailsettings.endpoint(profile, 'IMAP')['host']
    if not host:
        raise errors.Oops('I do not know your provider\'s mail server. Set FDB_IMAP_HOST, or paste replies with "reply".')
    return host


MAILBOX_WAIT = 120  # seconds of silence from the mail server before the run gives up


def reach(connect, host, options=None):
    """The connection to your mailbox, with a limit on how long the server may stay silent. One run works at a time, so
    a server that never answers must not hold up every run after it."""
    before = socket.getdefaulttimeout()
    socket.setdefaulttimeout(MAILBOX_WAIT)  # the connection made now keeps this limit for as long as it lives
    try:
        options = options or {'port': 993, 'implicit': True}
        context = mailsettings.context(options)
        if options['implicit']:
            connect = connect or imaplib.IMAP4_SSL
            if options['port'] == 993:
                return connect(host, ssl_context=context)
            return connect(host, options['port'], ssl_context=context)
        box = (connect or imaplib.IMAP4)(host, options['port'])
        try:
            if box.starttls(ssl_context=context)[0] != 'OK':
                raise errors.Oops('The mailbox refused STARTTLS. No password was sent.')
            return box
        except BaseException:
            box.shutdown()
            raise
    finally:
        socket.setdefaulttimeout(before)


def imap_day(stamp):
    """The day before a moment, as a mail server's search wants it, such as 28-Nov-2026, whatever language the computer
    speaks. A server searches by its own date for a message, in its own timezone (RFC 3501, 6.4.4), so a bounce that came
    minutes after an evening letter can carry an earlier date than the letter's. Starting a day early misses nothing."""
    moment = time.gmtime(stamp - clock.DAY)
    return '%02d-%s-%d' % (moment.tm_mday, 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()[moment.tm_mon - 1], moment.tm_year)


# Mail domains anyone can sign up at: a reply from one says nothing about which broker sent it.
SHARED_MAIL = {'gmail.com', 'googlemail.com', 'yahoo.com', 'outlook.com', 'hotmail.com', 'live.com', 'icloud.com', 'me.com', 'aol.com', 'proton.me', 'protonmail.com', 'gmx.com', 'gmx.net', 'mail.com', 'zoho.com', 'yandex.com'}
CLOSED = ('done', 'no_record', 'refused', 'bounced')
# Providers whose bounces come from a sister domain: Gmail's come from googlemail.com.
SISTER_DOMAINS = ({'gmail.com', 'googlemail.com'}, {'icloud.com', 'me.com', 'mac.com'})
DAEMONS = ('mailer-daemon', 'postmaster')
# Privacy-request platforms that write for many brokers from their own domain (Superset's notices name the broker only in
# the display name). Mail from one counts only when it quotes the request's reference or answers the ID its letter went
# out with: both went to that broker only.
# OneTrust, Forgetmenaut (fmnotify.com), DataGrail and datasubject.com often quote no reference, only the broker's name
# ("On behalf of X", "A message from X"): such a notice is listed for you to read and changes nothing.
PLATFORMS = ('trustsuperset.com', 'zendesk.com', 'atlassian.net', 'servicetitan.com', 'onetrust.com', 'fmnotify.com', 'datagrail.io', 'datasubject.com')
SUFFIXES = re.compile(r'\b(?:the|llc|l\.?l\.?c|inc|incorporated|ltd|limited|corp|corporation|co|company|plc|group|gmbh|s\.?a)\b\.?')


def core_name(name):
    return ' '.join(re.findall(r'[a-z0-9]+', SUFFIXES.sub(' ', str(name or '').lower())))


def named_request(state, sent, text):
    """The open request whose broker a platform's notice names, when it names exactly one broker (several entries of
    one broker in the list share its mail domain). A name of under five letters is too likely to be a word."""
    words = ' ' + core_name(text) + ' '
    found = [(addresses.email_domain(state['brokers'][r['broker']].get('email')), ref) for ref, r in sent.items() if r['state'] not in CLOSED
             and len(core_name(state['brokers'][r['broker']].get('name'))) >= 5 and ' ' + core_name(state['brokers'][r['broker']].get('name')) + ' ' in words]
    return found[0][1] if len({domain for domain, _ in found}) == 1 else ''


def platform(sender):
    return any(under(addresses.plain_domain(sender), base) for base in PLATFORMS)


# Replies it changed nothing for and that only the person can judge. A scheduled run may print to nobody, and each
# message is read once, so these wait in the records until "inbox" shows them.
LOOK = ('unconfirmed', 'stranger', 'unreadable', 'unclear')


def set_aside(state, found):
    waiting = state.setdefault('to_read', [])
    waiting += [clock.day(clock.now()) + '  ' + item['broker'] + ': ' + item['meaning'] + (' Subject: "' + item['subject'] + '".' if item.get('subject') else '')
                for item in found if item.get('kind') in LOOK]
    del waiting[:-50]


def under(domain, base):
    return bool(domain and base) and (domain == base or domain.endswith('.' + base))


def provider_domains(profile):
    """The domains your own mail provider writes from: your addresses', your sending and reading servers' (mail.example.org
    is example.org's), and their sister domains."""
    found = {addresses.email_domain(address) for address in person.own_emails(profile)}
    for host in (outbound.smtp_host(profile), mailsettings.endpoint(profile, 'IMAP')['host']):
        labels = str(host or '').strip().strip('.').lower().split('.')
        if len(labels) >= 2:
            found.add('.'.join(labels[1:] if len(labels) >= 3 else labels))
    for group in SISTER_DOMAINS:
        if found & group:
            found |= group
    return {domain for domain in found if domain}


def carries_sent_id(request, full):
    """Whether a mail quotes the ID one of the request's letters went out with."""
    return any(ident.strip('<> ').lower() in full for ident in request.get('sent_ids') or () if ident.strip('<> '))


def thread_ids(value):
    """The message IDs in In-Reply-To or References, lowercased and without the angle brackets."""
    text = str(value or '')
    parts = re.findall(r'<([^<>]+)>', text) or text.split()
    return [clean for clean in (part.strip().strip('<>').strip().lower() for part in parts) if clean]


def quoted_ids(message):
    """The message IDs a mail answers, by its own In-Reply-To and References headers."""
    return set(thread_ids(' '.join(str(value) for name in ('In-Reply-To', 'References') for value in message.get_all(name, ()))))


def answers_letter(request, quoted):
    """Whether those IDs include the one a letter of this request went out with."""
    return any(clean in quoted for clean in (str(ident or '').strip().strip('<>').strip().lower() for ident in request.get('sent_ids') or ()) if clean)


def automatic_reply(message):
    """Whether the mail says in its headers that an automatic responder sent it: RFC 3834's auto-replied, or the common
    X-Autoreply. A machine's label says nothing about what the mail asks for or refuses."""
    if any(str(value).split(';', 1)[0].strip().lower() == 'auto-replied' for value in message.get_all('Auto-Submitted') or ()):
        return True
    return any(str(value).strip().lower() == 'yes' for value in message.get_all('X-Autoreply') or ())


def fails_sender_checks(message):
    """Whether your mail provider found that a mail does not come from the domain it names. A provider writes what its
    checks found (SPF, DKIM, DMARC) at the top of each mail it takes in; only that top line is its own, a sender can add
    lines below it. No such line, or one that fails nothing, leaves the mail as it was read before."""
    lines = message.get_all('Authentication-Results') or []
    top = ' '.join(str(lines[0]).lower().split()) if lines else ''
    return bool(re.search(r'\bdmarc=fail\b', top) or re.search(r'\bspf=(?:fail|softfail)\b', top) and not re.search(r'\bdkim=pass\b', top))


def believed_bounce(profile, request, broker, sender, full, forged=False):
    """Whether a bounce can be acted on. Anyone can write "mailer-daemon" in front of their own domain, so that alone
    proves nothing. It is believed when it carries the ID one of the request's letters went out with, which only your
    provider, the broker's mail server and the broker ever saw; or when it comes from your own provider's mail server,
    or from the broker's own domain. A letter sent from your mail app has no ID on record, so those two still count."""
    if carries_sent_id(request, full):
        return True
    if forged:  # the name in front of it is all the other two go by
        return False
    domain, home = addresses.plain_domain(sender), addresses.email_domain(broker.get('email'))
    if sender.split('@')[0] in DAEMONS and any(under(domain, own) for own in provider_domains(profile)):
        return True
    return home not in SHARED_MAIL and under(domain, home)


def unreadable(state, sent, seen, ref, raw, problem):
    """One message the reader cannot take apart, such as one in a character set nobody knows. It is listed once, and
    the rest are still read: one odd message, or one made to trip the reader, must not stop every run after it."""
    try:
        ident = (email.message_from_bytes(raw, policy=email.policy.default)['Message-ID'] or '').strip()
    except Exception:
        ident = ''
    ident = ident or 'sha256:' + hashlib.sha256(raw).hexdigest()
    ref = ref or next((r for r in re.findall(r'req-[0-9a-f]{8}', raw.decode('utf-8', 'replace').lower()) if r in sent), '')
    if ident in seen:
        return None
    seen.add(ident)
    if not ref:
        return None
    return {'ref': ref, 'broker': state['brokers'][sent[ref]['broker']]['name'], 'kind': 'unreadable', 'answer': None,
            'meaning': 'Mail about this request came in that I could not read to the end (' + (str(problem) or type(problem).__name__)[:120] + '), '
                       'so check it yourself: open it in your mail app, and if it answers your request, paste it with "reply".'}


def yours(profile, mine, sender):
    """Mail you sent: from one of your addresses, or your own copy of a letter sent from a per-broker address."""
    return sender in mine or bool(profile.get('alias_domain')) and sender.endswith('@' + profile['alias_domain'])


def read_message(state, profile, sent, mine, seen, ref, how, raw, fallback=None, review=False):
    """What one downloaded message means for your requests: an item to list, or None for mail that is not about them."""
    if review:
        return web_read_message(state, profile, sent, mine, seen, ref, how, raw, fallback, review=True)
    message = email.message_from_bytes(raw, policy=email.policy.default)
    sender, part = addresses.sender(message['From']), message.get_body(('plain', 'html'))
    body = mailtext.part_text(part)
    stable = '\0'.join(str(v or '') for v in (message['From'], message['Date'], message['Subject'], body))
    ident = (message['Message-ID'] or '').strip() or ('sha256:' + hashlib.sha256(stable.encode('utf-8') if stable.strip('\0') else raw).hexdigest())
    full = (raw.decode('utf-8', 'replace') + ' '.join(mailtext.part_text(piece) for piece in message.walk() if piece.get_content_maintype() == 'text')).lower()  # decoded, so no line break splits an address
    bounce = how == 'bounce' or sender.split('@')[0] in DAEMONS or any(piece.get_content_type() == 'message/delivery-status' for piece in message.walk())
    quoted = quoted_ids(message)
    automatic = automatic_reply(message)
    if ref is None:  # a bounce carries a copy of the letter's headers, and so its reference, in a part of its own
        ref = next((r for r in re.findall(r'req-[0-9a-f]{8}', full) if r in sent), '') or next((r for r, request in sent.items() if answers_letter(request, quoted)), '')
        if not ref and fallback:
            ref, how = fallback, 'domain'
    if ident in seen or yours(profile, mine, sender):
        return None
    seen.add(ident)  # downloaded once, read once: a bounce of other mail, or of an old address, is not fetched again
    named = '' if ref or how != 'platform' else named_request(state, sent, str(message['From']) + '\n' + str(message['Subject']) + '\n' + body[:3000])
    if named:
        return {'ref': named, 'broker': state['brokers'][sent[named]['broker']]['name'], 'kind': 'unconfirmed', 'reads_as': replies.classify(body),
                'subject': addresses.printable(message['Subject'])[:200], 'answer': None,
                'meaning': 'A notice from ' + sender + ', a privacy-request platform, names this broker but not your request, so I changed nothing. '
                           'Read it yourself; if it answers your request, paste it with "reply".'}
    if not ref:
        return None
    broker = state['brokers'][sent[ref]['broker']]
    # A bounce counts only if it names the address the letter goes to now, wherever it was found: a letter sent
    # again to a corrected address has not bounced. A server still trying ("Action: delayed") has not given up.
    if bounce and (broker.get('email') or '\0').lower() not in full:
        return None
    body, body_unreadable = mailtext.visible_body(message)
    text = str(message['Subject'] or '') + '\n' + body[:replies.READ_LIMIT]
    actions = re.findall(r'^action:\s*([a-z]+)', full, re.M)
    if bounce and actions and 'failed' not in actions:
        return {'ref': ref, 'broker': broker['name'], 'kind': 'delayed', 'answer': None, 'meaning': 'Your mail server has not delivered the letter yet and is still trying. Nothing changed; if it gives up, that bounce will be read.'}
    forged = fails_sender_checks(message)
    if bounce and not believed_bounce(profile, sent[ref], broker, sender, full, forged):
        return {'ref': ref, 'broker': broker['name'], 'kind': 'unconfirmed', 'reads_as': replies.classify(text), 'subject': addresses.printable(message['Subject'])[:200], 'answer': None,
                'meaning': 'This says your letter bounced, but it came from ' + (sender or 'an unknown address') + ', which is neither your own mail provider nor the broker, '
                           'and it does not carry the ID your letter went out with. Anyone can put "mailer-daemon" in front of their own domain, so I changed nothing. '
                           'If your letter really did not arrive, paste this with "reply".'}
    # A mail names the request by its reference, or by answering the ID its letter went out with. That is read here, off
    # the mail as downloaded, so it counts the same however the mail was picked out of the mailbox.
    threaded = answers_letter(sent[ref], quoted)
    if how == 'domain' and ref not in full and not threaded and not (bounce and carries_sent_id(sent[ref], full)):
        return {'ref': ref, 'broker': broker['name'], 'kind': 'unconfirmed', 'reads_as': replies.classify(text), 'subject': addresses.printable(message['Subject'])[:200], 'answer': None,
                'meaning': 'Mail came from ' + sender + ', the broker\'s own domain, but it does not name your request, so I changed nothing: it could be about something else, such as an account you hold with them. Read it yourself; if it answers your request, paste it with "reply".'}
    if forged and not bounce:
        return {'ref': ref, 'broker': broker['name'], 'kind': 'unconfirmed', 'reads_as': replies.classify(text), 'subject': addresses.printable(message['Subject'])[:200], 'answer': None,
                'meaning': 'Mail that says it is from ' + (sender or 'an unknown address') + ' did not pass your mail provider\'s checks that it really comes from that domain, so I changed nothing. '
                           'Read it yourself; if you are sure it is theirs, paste it with "reply".'}
    reads = replies.classify(text, state.get('learned', ())) if bounce else ''
    if bounce and reads != 'bounced':
        # A bounce says one thing: the letter did not arrive. Mail dressed as one (a "mailer-daemon" name, a delivery-report
        # part) skips the checks a reply must pass, so whatever else it says (deleted, use our form, write to another
        # address) is not acted on.
        return {'ref': ref, 'broker': broker['name'], 'kind': 'unconfirmed', 'reads_as': reads, 'subject': addresses.printable(message['Subject'])[:200], 'answer': None,
                'meaning': 'Mail from ' + (sender or 'an unknown address') + ' looks like a delivery report, but it does not plainly say your letter could not be delivered, so I changed nothing. '
                           'Read it yourself; if it answers your request, paste it with "reply".'}
    # From the broker's own domain, or, where that domain is one anyone can sign up at, from the broker's own address only.
    home = addresses.email_domain(broker.get('email'))
    # Answering the letter's ID counts exactly as quoting the reference does, and no more: both show the writer has seen the
    # letter, not which company is writing, since a letter that is passed on takes its ID along. So a platform that does
    # either is read, and any other address is listed for you to read.
    theirs = sender == (broker.get('email') or '').lower() or home not in SHARED_MAIL and addresses.plain_domain(sender) == home or platform(sender) and (ref in full or threaded)
    if bounce or addresses.plain_domain(sender) and theirs:
        if body_unreadable and not bounce:
            return {'ref': ref, 'broker': broker['name'], 'kind': 'unreadable', 'answer': None, 'meaning': 'No readable text in this mail. Check the original message and paste the answer with reply.'}
        return replies.read_reply(state, ref, text, automatic=automatic)
    return {'ref': ref, 'broker': broker['name'], 'kind': 'stranger', 'answer': None, 'meaning': 'A reply came from ' + (sender or 'an unknown address') + ', which is not the broker\'s own address, so I changed nothing. Read it yourself; if it is theirs, paste it with "reply".'}


MISSING_FOLDERS = 'Not read, because your mailbox has no folder by this name (check FDB_IMAP_FOLDERS): '


def mail_folders():
    """The folders to read, from FDB_IMAP_FOLDERS (comma separated), INBOX when it is not set (the junk folder is then
    read after it, see junk_folders). A mail rule can file the brokers' replies into a folder of their own, where a look
    at INBOX alone never finds them."""
    return [name.strip() for name in os.environ.get('FDB_IMAP_FOLDERS', 'INBOX').split(',') if name.strip()]


def junk_folders(box):
    """The folders the server flags as junk (RFC 6154 \\Junk: Gmail's [Gmail]/Spam, many others' Junk), as it names them.
    Brokers' replies land there, notices from privacy-request platforms most of all. Read when FDB_IMAP_FOLDERS is not set."""
    try:
        status, lines = box.list()
    except Exception:  # a server without LIST, or one that refuses it, still has its INBOX read
        return []
    found = []
    for line in lines if status == 'OK' else ():
        match = re.match(rb'\(([^)]*)\) (?:"[^"]*"|NIL) (.+)$', line if isinstance(line, bytes) else b'')
        if match and b'\\junk' in match.group(1).lower():
            found.append(match.group(2).decode('ascii', 'replace'))
    return found


def imap_folder(name):
    """The folder name in the form IMAP takes (RFC 3501, 5.1.3). Plain ASCII stays as written, "&" becomes "&-", and
    every other run of letters goes into modified UTF-7, so "Données" becomes "Donn&AOk-es". imaplib sends a name as
    ASCII and stops at an accent. A name with a space, a quote or a backslash is quoted."""
    out, run = [], []

    def close_run():
        if run:
            out.append('&' + base64.b64encode(''.join(run).encode('utf-16-be')).decode('ascii').rstrip('=').replace('/', ',') + '-')
            run.clear()

    for letter in name:
        if ' ' <= letter <= '~':
            close_run()
            out.append('&-' if letter == '&' else letter)
        else:
            run.append(letter)
    close_run()
    wire = ''.join(out)
    return '"' + wire.replace('\\', '\\\\').replace('"', '\\"') + '"' if re.search(r'[ "\\]', wire) else wire


def inbox(state, password=None, connect=None, missing=None, interactive=False, gmail=None, *, recover_ref='', recover_subject=''):
    """Read the brokers' replies straight from your own mailbox, the way a mail app does: this computer to your
    provider, nobody in between. It only looks, it changes nothing there, and it asks only for mail about your requests:
    mail whose subject carries one of your references or whose In-Reply-To or References header quotes a letter's
    Message-ID, bounces, whose copy of your letter carries one, and mail from the domain of a broker with an open
    request, when no other open request shares that domain, since many brokers write back without the reference, and
    mail from the few privacy-request platforms in PLATFORMS, which counts only when it quotes one of your references or
    answers a letter's Message-ID; all of it from the day the letter went out. It asks the server once for the list and
    once for the headers it matches on, and downloads only the messages it reads. A reply is acted on only when it comes
    from the broker's own mail domain and names the request, by its reference or by answering the Message-ID its letter
    went out with, or is a bounce that names the address the letter goes to now and says the letter failed. Mail from
    the broker's domain that does not name the request, such as a receipt from a company you are also a customer of, and
    mail from any other address that answers a letter's Message-ID, is listed for you to read and changes nothing."""
    if gmail:
        return web_inbox(state, password, connect, missing, gmail, recover_ref=recover_ref, recover_subject=recover_subject)
    if recover_ref or recover_subject:
        raise errors.Oops('Only Gmail recovery is supported.')
    profile, out, seen = person.need_profile(state), [], set(state.get('read', []))
    mine = {address.lower() for address in person.own_emails(profile)}
    sent = {ref: r for ref, r in state['requests'].items() if r['sent_at'] and r['state'] not in ('draft', 'cancelled')}
    domains = {}
    by_message_id = {}
    for ref, request in sent.items():
        domain = addresses.email_domain(state['brokers'][request['broker']].get('email'))
        if domain and request['state'] not in CLOSED and domain not in SHARED_MAIL | {a.split('@')[-1] for a in mine}:
            domains.setdefault(domain, []).append(ref)
        for ident in request.get('sent_ids') or ():
            clean = str(ident or '').strip().strip('<>').strip().lower()
            if clean:
                by_message_id.setdefault(clean, ref)

    def match_header(sender, subject, ident, arrived, thread=''):
        sender = addresses.sender(sender)
        if (ident or '').strip() in seen or yours(profile, mine, sender):
            return None
        ref = next((r for r in re.findall(r'req-[0-9a-f]{8}', str(subject).lower()) if r in sent), None)
        if ref:
            return ref, 'subject', None
        ref = next((by_message_id[key] for key in thread_ids(thread) if key in by_message_id), None)
        if ref:
            return ref, 'thread', None
        refs = [r for r in domains.get(addresses.plain_domain(sender), []) if not arrived or arrived >= sent[r]['sent_at'] - clock.DAY]
        if sender.split('@')[0] in DAEMONS:
            return None, 'bounce', refs[0] if len(refs) == 1 else None
        if len(refs) == 1:
            return refs[0], 'domain', None
        # Last, so a broker whose own address is on a platform (FamilyTreeNow on its own Zendesk subdomain) is matched by its domain
        # as before. The reference is in the body, looked for once it is downloaded.
        if platform(sender):
            return None, 'platform', None

    def consume(pick, raw):
        ref, how, fallback = pick
        try:
            found = read_message(state, profile, sent, mine, seen, ref, how, raw, fallback)
        except Exception as problem:  # one odd message never stops the rest, nor every run after it
            found = unreadable(state, sent, seen, ref, raw, problem)
        if found:
            out.append(found)

    first = min((r['sent_at'] for r in sent.values()), default=0)
    settings = mailsettings.load(profile)
    try:
        if settings.get('transport') in cloudmail.PROVIDERS:
            if sent:
                client = cloudmail.connect(settings, interactive)
                for sender, subject, ident, arrived, thread, download in client.messages(first - clock.DAY):
                    pick = match_header(sender, subject, ident, arrived, thread)
                    if pick:
                        consume(pick, download())
            return out
        host = imap_host(profile)
        options = mailsettings.endpoint(profile, 'IMAP')
        password = password or mailsettings.password(profile, 'IMAP', options)
        with reach(connect, host, options) as box:
            box.login(options['user'], password)
            folders = [(name, imap_folder(name)) for name in mail_folders()]
            if 'FDB_IMAP_FOLDERS' not in os.environ:
                folders += [('', wire) for wire in junk_folders(box)]  # already as IMAP takes it; nobody typed its name
            for folder, wire in folders:
                # A folder the server does not have answers NO and is passed over.
                if box.select(wire, readonly=True)[0] != 'OK':
                    if missing is not None and folder:  # a typo in FDB_IMAP_FOLDERS would otherwise read nothing without a word
                        missing.append(folder)
                    continue
                # One search for everything since the first letter went out, and three header lines of each; the matching is
                # done here. Two requests to the server however many letters are out, and a message read before is not
                # downloaded again. Nothing that came before a letter is an answer to it.
                status, found_ids = box.search(None, 'SINCE', imap_day(first)) if sent else ('OK', [b''])
                numbers = (found_ids[0] or b'').split() if status == 'OK' and found_ids else []
                wanted = []
                for start in range(0, len(numbers), 500):
                    for item in box.fetch(b','.join(numbers[start:start + 500]), '(INTERNALDATE BODY.PEEK[HEADER.FIELDS (FROM SUBJECT MESSAGE-ID IN-REPLY-TO REFERENCES)])')[1]:
                        if not isinstance(item, tuple):  # a server may slip another message's flag change in
                            continue
                        try:  # header lines no parser takes are passed over, and the rest still looked at
                            head, arrived = email.message_from_bytes(item[1], policy=email.policy.default), imaplib.Internaldate2tuple(item[0])
                            thread = ' '.join(str(value) for name in ('In-Reply-To', 'References') for value in head.get_all(name, ()))
                            pick = match_header(head['From'], head['Subject'], head['Message-ID'], time.mktime(arrived) if arrived else None, thread)
                        except Exception:
                            continue
                        if pick:
                            wanted.append((pick, item[0].split()[0]))
                for pick, number in wanted:
                    raw = next((item[1] for item in box.fetch(number, '(BODY.PEEK[])')[1] if isinstance(item, tuple)), None)
                    if raw is not None:
                        consume(pick, raw)
    except ssl.SSLCertVerificationError:
        raise errors.Oops(mailsettings.CERT_HELP) from None
    except imaplib.IMAP4.error as problem:
        raise errors.Oops('Your mailbox said no (' + str(problem)[:120] + '). It wants an app password, and mail-app access (IMAP) switched on in your email settings.')
    finally:  # mail already acted on stays recorded when a run stops partway; read again, a refusal would count twice
        state['read'] = sorted(seen)
    return out


# Privacy Desk Gmail discovery and review (no CLI transport or automatic reply transitions).
DISCOVERY_DAYS = 90
DISCOVERY_BATCH = 50
DISCOVERY_CAP = 200
PRIVACY_SUBJECT = re.compile(
    r"\b(?:privacy[- ]+(?:rights?[- ]+)?request|data[- ]subject(?:[- ]access)?[- ]request|"
    r"personal[- ]data[- ]request|data[- ](?:deletion|erasure|access)[- ]request|"
    r"(?:gdpr|ccpa|dsar|dsr|dsgvo)[ -]+(?:request|anfrage)|dsar|"
    r"datenschutzanfrage|betroffenenanfrage|auskunftsanfrage|löschanfrage)\b", re.I)


def privacy_subject(subject, sender_name=""):
    """Match a rights request, not every email mentioning privacy or a ticket."""
    return bool(PRIVACY_SUBJECT.search(subject) or (
        replies.their_ref(subject) and re.search(r"\b(?:request logged successfully|request (?:submitted|received|created)|your request|one more step|verify your)\b", subject, re.I)
        and ("privacy" in sender_name.lower() or re.search(r"\b(?:request|case)\s+id\s*:", subject, re.I))))


def message_key(message, arrival=""):
    ident = str(message.get("Message-ID") or "").strip()
    if not ident:
        ident = "\0".join(str(message.get(field, "")) for field in ("From", "Subject", "Date")) + str(arrival or "")
    return hashlib.sha256(ident.encode("utf-8", "replace")).hexdigest()


def gmail_authenticated(message, sender):
    domain = addresses.plain_domain(sender)
    top = (message.get_all("Authentication-Results") or [""])[0]
    return bool(domain and domain not in SHARED_MAIL and not fails_sender_checks(message)
                and re.match(r"^mx\.google\.com\s*;", str(top).strip(), re.I)
                and len(message.get_all("From", [])) == 1 and len(message["From"].addresses) == 1
                and re.search(r"\bdmarc=pass\b[^;]*?\bheader\.from=" + re.escape(domain)
                              + r"(?=[;\s]|$)", str(top), re.I))


def external_matches(state, sent, sender, identifier):
    domain = addresses.plain_domain(sender)
    if not identifier or not domain or domain in SHARED_MAIL:
        return []
    return [ref for ref, r in sent.items() if domain == addresses.email_domain(state["brokers"][r["broker"]].get("email"))
            and identifier.casefold() in {str(x).casefold() for x in [r.get("their_ref", ""), *r.get("their_refs", [])]}]


def candidate_message(state, profile, sent, mine, seen, raw, head, key, arrived, *, refresh=False, recovered=False, hint_ref=None, manual=False):
    """Discover first; only exact, independently authenticated correlations may
    change a case. The web worker stores a separate local display and masked AI excerpt."""
    sender = addresses.sender(head["From"])
    domain = addresses.plain_domain(sender)
    subject = str(head.get("Subject") or "")[:300]
    identifier = replies.their_ref(subject)
    item = {"kind": "candidate", "id": key, "subject": subject, "domain": domain,
            "external_id": identifier, "authenticated": False, "text": "", "attachments": 0,
            "at": int(time.mktime(arrived)) if arrived else clock.now(), "refresh": refresh, "recovered": recovered,
            "candidates": [ref for ref, r in sent.items()
                           if domain and domain not in SHARED_MAIL and
                           under(domain, addresses.email_domain(state["brokers"][r["broker"]].get("email")))
                           and (not arrived or time.mktime(arrived) >= r["sent_at"] - clock.DAY)]}
    if not raw or len(raw) >= 2097152:
        item["unreadable"] = True
        return item
    try:
        message = email.message_from_bytes(raw, policy=email.policy.default)
        if addresses.sender(message["From"]) != sender or message_key(message, arrived) != key:
            item["unreadable"] = True
            return item
        if any(piece.get_content_type() == "message/delivery-status" for piece in message.walk()):
            return None  # delivery reports have separate, stricter handling
        item["authenticated"] = gmail_authenticated(message, sender)
        body, unreadable = mailtext.visible_body(message)
        text = subject + "\n" + body
        item.update(text=text, body=body, unreadable=unreadable)
        item["attachments"] = min(100, sum(1 for _ in message.iter_attachments()))
        item["external_id"] = identifier or replies.their_ref(text, text)
        # A previous release might have marked this very mail read without
        # recording the text. Re-discover it, but never replay old case changes.
        ident = str(message.get("Message-ID") or "").strip()
        refs = set(re.findall(r"req-[0-9a-f]{8}", text.lower()))
        matched = [ref for ref in refs if ref in sent]
        how = "subject"
        if not refs:
            matched = external_matches(state, sent, sender, item["external_id"])
            how = "external"
        # References in the quoted original or the thread are useful suggestions,
        # not proof that a different sender may change the case.
        hints = set(r for r in refs if r in sent)
        if hint_ref in sent:
            hints.add(hint_ref)
        hints = {r for r in hints if not arrived or time.mktime(arrived) >= sent[r]["sent_at"] - clock.DAY}
        if not refs and not hints:
            hints.update(external_matches(state, sent, sender, item["external_id"]))
        if len(hints) == 1 and (not refs or refs == hints):
            item["suggested_ref"] = next(iter(hints))
        item["candidates"] = sorted(set(item["candidates"]) | hints)
        if not refresh and not recovered and not manual and not unreadable and item["authenticated"] and ident not in seen and len(matched) == 1 and (not refs or refs == {matched[0]}):
            ref = matched[0]
            if domain == addresses.email_domain(state["brokers"][sent[ref]["broker"]].get("email")):
                if not arrived or time.mktime(arrived) >= sent[ref]["sent_at"] - clock.DAY:
                    found = read_message(state, profile, sent, mine, seen, ref, how, raw, review=True)
                    if found and found["kind"] == "review":
                        return found
    except Exception:
        item["unreadable"] = True
        item["text"] = ""
    return item


def web_read_message(state, profile, sent, mine, seen, ref, how, raw, fallback=None, review=False):
    """What one downloaded message means for your requests: an item to list, or None for mail that is not about them."""
    message = email.message_from_bytes(raw, policy=email.policy.default)
    sender, part = addresses.sender(message['From']), message.get_body(('plain', 'html'))
    body = mailtext.part_text(part)
    stable = '\0'.join(str(v or '') for v in (message['From'], message['Date'], message['Subject'], body))
    ident = (message['Message-ID'] or '').strip() or ('sha256:' + hashlib.sha256(stable.encode('utf-8') if stable.strip('\0') else raw).hexdigest())
    full = (raw.decode('utf-8', 'replace') + ' '.join(mailtext.part_text(piece) for piece in message.walk() if piece.get_content_maintype() == 'text')).lower()  # decoded, so no line break splits an address
    bounce = how == 'bounce' or sender.split('@')[0] in DAEMONS or any(piece.get_content_type() == 'message/delivery-status' for piece in message.walk())
    if ref is None:  # a bounce carries a copy of the letter's headers, and so its reference, in a part of its own
        ref = next((r for r in re.findall(r'req-[0-9a-f]{8}', full) if r in sent), '')
        if not ref and fallback:
            ref, how = fallback, 'domain'
    if ident in seen or yours(profile, mine, sender):
        return None
    seen.add(ident)  # downloaded once, read once: a bounce of other mail, or of an old address, is not fetched again
    if not ref:
        return None
    broker = state['brokers'][sent[ref]['broker']]
    # A bounce counts only if it names the address the letter goes to now, wherever it was found: a letter sent
    # again to a corrected address has not bounced. A server still trying ("Action: delayed") has not given up.
    if bounce and (broker.get('email') or '\0').lower() not in full:
        return None
    body, body_unreadable = mailtext.visible_body(message)
    text = str(message['Subject'] or '') + '\n' + body
    actions = re.findall(r'^action:\s*([a-z]+)', full, re.M)
    if bounce and actions and 'failed' not in actions:
        return {'ref': ref, 'broker': broker['name'], 'kind': 'delayed', 'answer': None, 'meaning': 'Your mail server has not delivered the letter yet and is still trying. Nothing changed; if it gives up, that bounce will be read.'}
    forged = fails_sender_checks(message)
    if bounce and not believed_bounce(profile, sent[ref], broker, sender, full, forged):
        return {'ref': ref, 'broker': broker['name'], 'kind': 'unconfirmed', 'reads_as': replies.classify(text), 'subject': addresses.printable(message['Subject'])[:200], 'answer': None,
                'meaning': 'This says your letter bounced, but it came from ' + (sender or 'an unknown address') + ', which is neither your own mail provider nor the broker, '
                           'and it does not carry the ID your letter went out with. Anyone can put "mailer-daemon" in front of their own domain, so I changed nothing. '
                           'If your letter really did not arrive, paste this with "reply".'}
    if how == 'domain' and ref not in full and not (bounce and carries_sent_id(sent[ref], full)):
        return {'ref': ref, 'broker': broker['name'], 'kind': 'unconfirmed', 'reads_as': replies.classify(text), 'subject': addresses.printable(message['Subject'])[:200], 'answer': None,
                'meaning': 'Mail came from ' + sender + ', the broker\'s own domain, but it does not name your request, so I changed nothing: it could be about something else, such as an account you hold with them. Read it yourself; if it answers your request, paste it with "reply".'}
    if forged and not bounce:
        return {'ref': ref, 'broker': broker['name'], 'kind': 'unconfirmed', 'reads_as': replies.classify(text), 'subject': addresses.printable(message['Subject'])[:200], 'answer': None,
                'meaning': 'Mail that says it is from ' + (sender or 'an unknown address') + ' did not pass your mail provider\'s checks that it really comes from that domain, so I changed nothing. '
                           'Read it yourself; if you are sure it is theirs, paste it with "reply".'}
    reads = replies.classify(text, state.get('learned', ())) if bounce else ''
    if bounce and reads != 'bounced':
        # A bounce says one thing: the letter did not arrive. Mail dressed as one (a "mailer-daemon" name, a delivery-report
        # part) skips the checks a reply must pass, so whatever else it says (deleted, use our form, write to another
        # address) is not acted on.
        return {'ref': ref, 'broker': broker['name'], 'kind': 'unconfirmed', 'reads_as': reads, 'subject': addresses.printable(message['Subject'])[:200], 'answer': None,
                'meaning': 'Mail from ' + (sender or 'an unknown address') + ' looks like a delivery report, but it does not plainly say your letter could not be delivered, so I changed nothing. '
                           'Read it yourself; if it answers your request, paste it with "reply".'}
    if bounce or addresses.plain_domain(sender) and (sender == (broker.get('email') or '').lower() or (addresses.email_domain(broker.get('email')) not in SHARED_MAIL and addresses.plain_domain(sender) == addresses.email_domain(broker.get('email')))):
        if review:
            # The web worker must decide what may change before a reply can
            # redirect a draft, queue a notice, or close a case.
            refs = set(re.findall(r'req-[a-f0-9]{8}', text.lower()))
            thread = {x.lower() for x in re.findall(r'<[^<>\s]+>', str(message.get('In-Reply-To', '')) + ' ' + str(message.get('References', '')))}
            known_id = replies.their_ref(str(message.get("Subject") or ""))
            trusted = (not bounce and gmail_authenticated(message, sender)
                       and (refs == {ref} or (not refs and (
                           bool({x.lower() for x in sent[ref].get('sent_ids', [])} & thread)
                           or how == "external" and external_matches(state, sent, sender, known_id) == [ref]))))
            item = {'ref': ref, 'kind': 'review' if trusted else 'unconfirmed',
                    'text': text if trusted and not body_unreadable else '',
                    'body': body if trusted else '', 'subject': str(message['Subject'] or '')[:300]}
            if trusted and body_unreadable and not any(message.iter_attachments()):
                return {'ref': ref, 'kind': 'unreadable'}
            if trusted:
                attachments = [p for p in message.iter_attachments()]
                if attachments:
                    from . import documents
                    item['document'] = documents.extract(attachments)
            return item
        if body_unreadable and not bounce:
            return {"ref": ref, "broker": broker["name"], "kind": "unreadable", "answer": None,
                    "meaning": "No readable text in this mail. Check the original message and paste the answer with reply."}
        return replies.read_reply(state, ref, text)
    return {'ref': ref, 'broker': broker['name'], 'kind': 'stranger', 'answer': None, 'meaning': 'A reply came from ' + (sender or 'an unknown address') + ', which is not the broker\'s own address, so I changed nothing. Read it yourself; if it is theirs, paste it with "reply".'}


MISSING_FOLDERS = 'Not read, because your mailbox has no folder by this name (check FDB_IMAP_FOLDERS): '



def special_folder(box, flag):
    """Use only the server-advertised SPECIAL-USE folder, never a guessed localized name."""
    try:
        status, rows = box.list()
        if status != 'OK':
            return None
        for row in rows:
            if not isinstance(row, bytes):
                continue
            match = re.fullmatch(rb'\(([^)]*)\) (?:NIL|"[^"]*") (.+)', row)
            if match and flag.encode().lower() in match[1].lower().split():
                folder = match[2]
                # Already IMAP-encoded; allow only one safe quoted or atomic mailbox argument.
                if re.fullmatch(rb'"[^"\r\n\\]*"|[^"\s\r\n\\(){}]+', folder):
                    return folder
    except (AttributeError, TypeError, ValueError, imaplib.IMAP4.error):
        pass
    return None


def sent_handoffs(state, password, gmail):
    """Only positive, exact Message-ID / sender / recipient evidence can resolve a pending send."""
    pending = [r for r in state['requests'].values() if r.get('pending')]
    if not pending:
        return []
    found = []
    with gmail() as box:
        username = state['profile']['email']
        box.login(username, password)
        folder = special_folder(box, r'\Sent')
        if not folder or box.select(folder, readonly=True)[0] != 'OK':
            return []
        for r in pending:
            ident = r['pending'].get('id', '')
            if not re.fullmatch(r'<[^<>\s"\\]+@[^<>\s"\\]+>', ident):
                continue
            status, nums = box.uid('SEARCH', None, 'HEADER', 'Message-ID', '"' + ident + '"')
            if status != 'OK' or not nums or not isinstance(nums[0], bytes):
                continue
            for number in nums[0].split()[:10]:
                if not number.isdigit():
                    continue
                status, parts = box.uid('FETCH', number, '(BODY.PEEK[HEADER.FIELDS (FROM TO MESSAGE-ID)])')
                if status != 'OK':
                    continue
                for item in parts:
                    if not isinstance(item, tuple):
                        continue
                    header = email.message_from_bytes(item[1], policy=email.policy.default)
                    recipient = state['brokers'][r['broker']].get('email', '').lower()
                    if (str(header.get('Message-ID', '')).strip() == ident and
                            addresses.sender(header.get('From', '')).lower() == username.lower() and
                            addresses.sender(header.get('To', '')).lower() == recipient):
                        found.append(r['ref'])
                        break
                if r['ref'] in found:
                    break
    return found



def web_inbox(state, password=None, connect=imaplib.IMAP4_SSL, missing=None, gmail=None, *, recover_ref="", recover_subject=""):
    """Read the brokers' replies straight from your own mailbox, the way a mail app does: this computer to your
    provider, nobody in between. It only looks, it changes nothing there, and it asks only for mail about your requests:
    mail whose subject carries one of your references, bounces, whose copy of your letter carries one, and mail from the
    domain of a broker with an open request, when no other open request shares that domain, since many brokers write
    back without the reference; all of it from the day the letter went out. It asks the server once for the list and
    once for the senders and subjects, and downloads only the messages it reads. A reply is acted on only when it comes from the broker's
    own mail domain and names the request, or is a bounce that names the address the letter goes to now and says the
    letter failed. Mail from the broker's domain that does not name the request, such as a receipt from a company you
    are also a customer of, is listed for you to read and changes nothing."""
    profile, out, seen = person.need_profile(state), [], set(state.get('read', []))
    host, mine = (None if gmail else imap_host(profile)), {address.lower() for address in person.own_emails(profile)}
    sent = {ref: r for ref, r in state['requests'].items() if r['sent_at'] and r['state'] not in ('draft', 'cancelled')}
    if recover_ref and (not gmail or recover_ref not in sent):
        raise errors.Oops("Only a previously sent case can be recovered from Gmail.")
    target_subject = " ".join(recover_subject.casefold().split())
    recorded_keys = ({row.get("source_key") for row in state.get("inbox", []) if row.get("local_text")} |
                     {r.get("source_key") for r in state["requests"].values() if r.get("local_text")}) if recover_ref else set()
    discovery_seen = set(state.get("privacy_mail_seen", [])) if gmail else set()
    discovery_added = []
    # Re-read pending legacy previews independently of the discovery cap.
    # Their original identity must match, and they must not replay a case action.
    repairs = {m["id"]: m for m in state.get("unmatched_mail", [])
               if m.get("text_version") != mailtext.VERSION} if gmail else {}
    pending_ids = {m["id"] for m in state.get("unmatched_mail", [])} if gmail else set()
    repair_scheduled = set()
    repair_budget = DISCOVERY_BATCH
    capacity = max(0, min(DISCOVERY_BATCH, DISCOVERY_CAP - len(state.get("unmatched_mail", [])))) if gmail else 0
    domains = {}
    for ref, request in sent.items():
        domain = addresses.email_domain(state['brokers'][request['broker']].get('email'))
        if domain and request['state'] not in CLOSED and domain not in SHARED_MAIL | {a.split('@')[-1] for a in mine}:
            domains.setdefault(domain, []).append(ref)
    try:
        with (gmail() if gmail else reach(connect, host)) as box:
            if gmail:
                box.login(profile['email'], password)
            else:
                box.login(os.environ.get('FDB_SMTP_USER') or profile['email'], password or os.environ.get('FDB_SMTP_PASS') or '')
            all_mail = special_folder(box, r'\All') if gmail else None
            folders = [all_mail or 'INBOX'] if gmail else mail_folders()
            for folder in folders:
                # A folder the server does not have answers NO and is passed over.
                if box.select(folder if isinstance(folder, bytes) else imap_folder(folder), readonly=True)[0] != 'OK':
                    if missing is not None:  # a typo in FDB_IMAP_FOLDERS would otherwise read nothing without a word
                        missing.append(folder)
                    continue
                # One search for everything since the first letter went out, and three header lines of each; the matching is
                # done here. Two requests to the server however many letters are out, and a message read before is not
                # downloaded again. Nothing that came before a letter is an answer to it.
                first = min((r['sent_at'] for r in sent.values()), default=0)
                if gmail:
                    recent = clock.now() - DISCOVERY_DAYS * clock.DAY
                    first = min(first, recent) if sent else recent
                    first = min([first] + [m["at"] for m in repairs.values() if m.get("at")])
                if recover_ref:
                    first = max(sent[recover_ref]["sent_at"] - clock.DAY, clock.now() - DISCOVERY_DAYS * clock.DAY)
                status, found_ids = box.search(None, 'SINCE', imap_day(first)) if sent or gmail else ('OK', [b''])
                if gmail and (status != 'OK' or not found_ids):
                    raise errors.Oops('IMAP search failed.')
                numbers = (found_ids[0] or b'').split() if status == 'OK' and found_ids else []
                wanted = []
                targeted = []
                headers_by_number = {}
                header_query = ('(INTERNALDATE BODY.PEEK[HEADER.FIELDS (FROM SUBJECT MESSAGE-ID IN-REPLY-TO REFERENCES DATE)])'
                                if gmail else '(INTERNALDATE BODY.PEEK[HEADER.FIELDS (FROM SUBJECT MESSAGE-ID)])')
                for start in range(0, len(numbers), 500):
                    status, headers = box.fetch(b','.join(numbers[start:start + 500]), header_query)
                    if gmail and (status != 'OK' or not any(isinstance(item, tuple) for item in headers)):
                        raise errors.Oops('IMAP headers unavailable.')
                    for item in headers:
                        if not isinstance(item, tuple):  # a server may slip another message's flag change in
                            continue
                        try:  # header lines no parser takes are passed over, and the rest still looked at
                            head, arrived = email.message_from_bytes(item[1], policy=email.policy.default), imaplib.Internaldate2tuple(item[0])
                            sender, number = addresses.sender(head['From']), item[0].split()[0]
                            already_read = (head['Message-ID'] or '').strip() in seen
                            if yours(profile, mine, sender) or (already_read and not gmail):
                                continue
                            if gmail:
                                key = message_key(head, arrived)
                                # An already handled or dismissed finding stays handled.
                                if key in pending_ids:
                                    if not recover_ref and key in repairs and key not in repair_scheduled and repair_budget:
                                        wanted.append((None, number, "candidate-refresh", (head, key, arrived)))
                                        repair_scheduled.add(key)
                                        repair_budget -= 1
                                    continue
                            # Most precise first: a reference in the subject, then a bounce, whose copy of the letter carries one,
                            # then the domain of a broker with an open request that no other open request shares, since many
                            # brokers write back without the reference, from the day before its letter went out.
                            ref = next((r for r in re.findall(r'req-[0-9a-f]{8}', str(head['Subject']).lower()) if r in sent), None)
                            if not ref and gmail:
                                ids = {x.lower() for x in re.findall(r'<[^<>\s]+>', str(head.get('In-Reply-To', '')) + ' ' + str(head.get('References', '')))}
                                matches = [r for r, request in sent.items() if ids & {x.lower() for x in request.get('sent_ids', [])}]
                                if len(matches) == 1:
                                    ref = matches[0]
                            refs = [r for r in domains.get(addresses.plain_domain(sender), []) if not arrived or time.mktime(arrived) >= sent[r]['sent_at'] - clock.DAY]
                        except Exception:
                            continue
                        if recover_ref:
                            if sender.split('@')[0] in DAEMONS or key in recorded_keys:
                                continue
                            subject = str(head.get("Subject") or "")[:300]
                            exact = bool(target_subject and " ".join(subject.casefold().split()) == target_subject)
                            ticket = external_matches(state, sent, sender, replies.their_ref(subject))
                            privacy = privacy_subject(subject, str(head.get("From") or ""))
                            if ref == recover_ref or exact or recover_ref in ticket or privacy:
                                priority = 0 if ref == recover_ref else 1 if exact or recover_ref in ticket else 2 if recover_ref in refs else 3
                                targeted.append((priority, -int(number), (ref, number, "candidate-targeted", (head, key, arrived))))
                            continue
                        if gmail and sender.split('@')[0] not in DAEMONS:
                            subject = str(head.get("Subject") or "")[:300]
                            external = replies.their_ref(subject)
                            potential = bool(ref) or privacy_subject(subject, str(head.get("From") or "")) or bool(external_matches(state, sent, sender, external))
                            recent = not arrived or time.mktime(arrived) >= clock.now() - DISCOVERY_DAYS * clock.DAY
                            if key in discovery_seen:
                                continue
                            # Older releases could mark a tracked thread read without
                            # preserving the actual reply. Recover it as a finding,
                            # never replay a transition. Fresh exact matches still go
                            # through the strict direct-reply checks.
                            if potential and recent and (already_read or not ref):
                                if capacity:
                                    wanted.append((ref, number, "candidate-recovered" if already_read else "candidate", (head, key, arrived)))
                                    discovery_seen.add(key)
                                    capacity -= 1
                                continue
                        if already_read:
                            continue
                        if gmail:
                            headers_by_number[number] = (head, key, arrived)
                        if ref:
                            wanted.append((ref, number, 'subject', None))
                        elif sender.split('@')[0] in DAEMONS:
                            wanted.append((None, number, 'bounce', refs[0] if len(refs) == 1 else None))
                        elif len(refs) == 1:
                            wanted.append((refs[0], number, 'domain', None))
                if recover_ref:
                    # Explicit searches are bounded and prioritize the exact
                    # case/thread or typed subject, then recent privacy replies.
                    wanted = [entry for _, _, entry in sorted(targeted, key=lambda x: x[:2])[:DISCOVERY_BATCH]]
                targeted_keys = set()
                for ref, number, how, fallback in wanted:
                    if recover_ref and (capacity <= 0 or fallback[1] in targeted_keys):
                        continue
                    if recover_ref:
                        targeted_keys.add(fallback[1])
                    query = '(BODY.PEEK[]<0.2097152>)' if gmail else '(BODY.PEEK[])'
                    status, parts = box.fetch(number, query)
                    raw = next((item[1] for item in parts if isinstance(item, tuple)), None)
                    if gmail and (status != 'OK' or not raw):
                        raise errors.Oops('IMAP body unavailable.')
                    if raw is None:  # a server may send no body: try again next time
                        continue
                    if how in ("candidate", "candidate-refresh", "candidate-recovered", "candidate-targeted"):
                        head, key, arrived = fallback
                        try:
                            actual = email.message_from_bytes(raw, policy=email.policy.default)
                            if message_key(actual, arrived) != key or addresses.sender(actual["From"]) != addresses.sender(head["From"]):
                                continue
                        except Exception:
                            continue
                        found = candidate_message(state, profile, sent, mine, seen, raw, head, key, arrived,
                                                  refresh=how == "candidate-refresh", recovered=how in ("candidate-recovered", "candidate-targeted"),
                                                  hint_ref=ref, manual=how == "candidate-targeted")
                        if how == "candidate-targeted":
                            if not found or found["kind"] != "candidate" or recover_ref not in found.get("candidates", []):
                                continue
                            exact = bool(target_subject and " ".join(found["subject"].casefold().split()) == target_subject)
                            if found.get("suggested_ref") != recover_ref and ref != recover_ref and not exact:
                                continue
                            if key not in discovery_seen:
                                discovery_added.append(key)
                                discovery_seen.add(key)
                            capacity -= 1
                            out.append(found)
                            continue
                        if how != "candidate-refresh" or key not in discovery_seen:
                            discovery_added.append(key)
                        if found:
                            if found["kind"] == "review":
                                found["source_key"] = key
                            out.append(found)
                        continue
                    if gmail:
                        head, key, arrived = headers_by_number[number]
                        # IMAP sequence numbers can move if another client deletes
                        # a message during the fetch. Never correlate the wrong body.
                        try:
                            actual = email.message_from_bytes(raw, policy=email.policy.default)
                            if message_key(actual, arrived) != key or addresses.sender(actual["From"]) != addresses.sender(head["From"]):
                                continue
                        except Exception:
                            continue
                    try:
                        found = read_message(state, profile, sent, mine, seen, ref, how, raw, fallback, review=bool(gmail))
                    except Exception as problem:  # one odd message never stops the rest, nor every run after it
                        found = unreadable(state, sent, seen, ref, raw, problem)
                    if not found and gmail and how == "subject" and capacity and key not in discovery_seen:
                        # Some senders omit Message-ID, so header-only seen
                        # checks cannot detect a legacy content-hash entry.
                        if not any(piece.get_content_type() == "message/delivery-status" for piece in actual.walk()):
                            candidate = candidate_message(state, profile, sent, mine, seen, raw, head, key, arrived,
                                                          hint_ref=ref, recovered=True)
                            if candidate:
                                out.append(candidate)
                                discovery_added.append(key)
                                discovery_seen.add(key)
                                capacity -= 1
                        continue
                    if found:
                        if gmail and len(raw) >= 2097152:
                            found = {'ref': found['ref'], 'kind': 'unreadable'}
                        if gmail:
                            # A new exact/thread reply whose trust checks fail must
                            # still be readable to the owner, but not change a case.
                            report = how == "bounce" or any(piece.get_content_type() == "message/delivery-status" for piece in actual.walk())
                            doubtful = found["kind"] in ("unconfirmed", "stranger", "unreadable")
                            correlated = how == "subject"
                            if doubtful and not report and how == "domain":
                                try:
                                    body, _ = mailtext.visible_body(actual)
                                    correlated = ref in set(re.findall(r"req-[a-f0-9]{8}", body.lower()))
                                except Exception:
                                    correlated = False
                            if not report and correlated and doubtful:
                                if capacity:
                                    candidate = candidate_message(state, profile, sent, mine, seen, raw, head, key, arrived,
                                                                  hint_ref=ref, manual=True)
                                    if candidate:
                                        out.append(candidate)
                                        discovery_added.append(key)
                                        discovery_seen.add(key)
                                        capacity -= 1
                                        continue
                                # At capacity, leave the ID out of the discovery
                                # ledger so a later run can recover the original.
                            else:
                                found["source_key"] = key
                                if key not in discovery_seen:
                                    discovery_added.append(key)
                                    discovery_seen.add(key)
                        out.append(found)
    except imaplib.IMAP4.error as problem:
        raise errors.Oops('Your mailbox said no (' + str(problem)[:120] + '). It wants an app password, and mail-app access (IMAP) switched on in your email settings.')
    finally:  # mail already acted on stays recorded when a run stops partway; read again, a refusal would count twice
        state['read'] = sorted(seen)
        if gmail and discovery_added:
            state['privacy_mail_seen'] = (state.get('privacy_mail_seen', []) + discovery_added)[-10000:]
    return out
