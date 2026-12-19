"""Phone companies (tel-*): written to only once they are yours, with a letter that keeps the account and service;
their own forms get a fill bookmark; the shipped list is checked and dated."""

import contextlib
import io
import json
import os
import re
import urllib.parse
from email.message import EmailMessage
from pathlib import Path
from unittest import mock

from fuck_data_brokers import cli, clock, errors, inbound, laws, mcp_server, pages, person, records, registry, replies, roster, storage, telecom, templates, tracker

from .support import FdbCase
from .test_inbox import imap_heads

SAMPLE = {'carriers': [
    {'name': 'Example Mobile', 'country': 'us', 'email': 'privacy@mobile.example', 'website': 'https://www.mobile.example', 'brands': ['Sample Talk'],
     'steps': [['Turn off the ad program while signed in.', 'https://www.mobile.example/privacy']], 'evidence': 'https://www.mobile.example/privacy', 'checked': '2026-12-19'},
    {'name': 'Example Wireless', 'country': 'us', 'website': 'https://www.wireless.example', 'rights_url': 'https://www.wireless.example/optout',
     'form_needs': 'the account owner\'s name and ZIP code', 'evidence': 'https://www.wireless.example/optout', 'checked': '2026-12-19'},
    {'name': 'Example Canada', 'country': 'ca', 'email': 'privacy@canada.example', 'request_subject': 'Advertising IDs Opt-out', 'website': 'https://www.canada.example',
     'evidence': 'https://www.canada.example/privacy', 'checked': '2026-12-19'}],
    'looked_at': [{'name': 'Example Refused', 'country': 'us', 'why': 'its pages refused automated readers'}]}
PHONE = '+1 555 0100'  # not a shape the repository's leak check looks for


class TelecomTests(FdbCase):
    def setUp(self):
        super().setUp()
        registry.TEL_LIST = Path(self.folder.name, 'telecom.json')
        registry.TEL_LIST.write_text(json.dumps(SAMPLE), encoding='utf-8')

    def carriers(self, place='california'):
        self.person(place)
        roster.take(self.state, registry.read_more())

    def test_the_shipped_list_is_complete_dated_and_read_on_the_companies_own_pages(self):
        shipped = json.loads(self.telecom.read_text(encoding='utf-8'))
        others = {registry.name_key(entry['name']) for file, group in ((self.platforms, 'platforms'), (self.more, 'brokers'))
                  for entry in json.loads(file.read_text(encoding='utf-8')).get(group, [])}
        keys = [telecom.key_of(carrier['name']) for carrier in shipped['carriers']]
        self.assertEqual(len(keys), len(set(keys)))
        for carrier in shipped['carriers']:
            self.assertIn(carrier['country'], registry.COUNTRY_PLACES)
            self.assertTrue(carrier.get('email') or carrier.get('rights_url'), carrier['name'] + ' has no way in')
            self.assertTrue(carrier['evidence'].startswith('https://'))
            self.assertRegex(carrier['checked'], r'^\d{4}-\d\d-\d\d$')
            self.assertNotIn(registry.name_key(carrier['name']), others, carrier['name'] + ' is also a platform or broker: one company, one entry')
            for step in carrier.get('steps', []):
                self.assertEqual(len(step), 2)
                self.assertTrue(step[1].startswith('https://'))
        for entry in shipped['looked_at']:
            self.assertEqual(sorted(entry), ['country', 'name', 'why'])

    def test_a_carrier_joins_the_list_for_its_own_country_only(self):
        found = registry.read_more()
        self.assertEqual(found['tel-example-mobile']['only'], sorted(laws.US_PLACES))
        self.assertEqual(found['tel-example-canada']['only'], ['canada_other', 'quebec'])
        self.assertEqual(found['tel-example-canada']['request_subject'], 'Advertising IDs Opt-out')
        self.assertEqual(found['tel-example-mobile']['source'], 'phone company, read on its own pages')
        self.carriers('canada_other')
        self.assertEqual([row['name'] for row in telecom.listing(self.state)['carriers']], ['Example Canada'])
        self.assertEqual(telecom.listing(self.state)['not_on_the_list_yet'], [])

    def test_no_carrier_is_written_to_until_one_is_yours(self):
        self.carriers()
        written = tracker.prepare(self.state, 100) + tracker.prepare_forms(self.state, 100)
        self.assertTrue(written)
        self.assertFalse([r for r in written if telecom.is_tel(r['broker'])])
        self.assertEqual(roster.find_brokers(self.state, 'Example Mobile')['brokers'][0]['status'], roster.TEL_STATUS)

    def test_a_brand_finds_the_company_that_answers_for_it(self):
        self.carriers()
        self.assertEqual(telecom.one(self.state, 'sample talk'), 'tel-example-mobile')
        self.assertEqual(telecom.one(self.state, 'Example Wireless'), 'tel-example-wireless')
        with self.assertRaisesRegex(errors.Oops, 'More than one'):
            telecom.one(self.state, 'Example')
        with self.assertRaisesRegex(errors.Oops, 'No phone company'):
            telecom.one(self.state, 'Example Canada')  # not for someone in California
        with self.assertRaisesRegex(errors.Oops, 'Name your phone company'):
            telecom.one(self.state, ' ')

    def test_a_phone_number_is_checked_and_kept(self):
        self.assertEqual(telecom.clean_phone('  +1  555 0100 '), PHONE)
        self.assertEqual(telecom.clean_phone(''), '')
        for bad in ('call me', '12', '+1 555 0100 0000 0000 0'):
            with self.assertRaises(errors.Oops):
                telecom.clean_phone(bad)
        self.carriers()
        telecom.choose(self.state, 'tel-example-mobile', PHONE)
        telecom.choose(self.state, 'tel-example-mobile')
        self.assertEqual(self.state['telecom'], {'tel-example-mobile': {'phone': PHONE}})

    def test_general_broker_never_inherits_a_carrier_phone(self):
        self.carriers()
        key = 'tel-example-mobile'
        telecom.choose(self.state, key, PHONE)
        profile = dict(self.state['profile'], phone=PHONE)
        self.assertNotIn('phone', telecom.with_phone(self.state, 'more-other-broker', profile))
        self.assertEqual(telecom.with_phone(self.state, key, profile)['phone'], PHONE)

    def test_your_carrier_gets_a_letter_that_keeps_the_account_and_gives_your_number(self):
        self.carriers()
        telecom.choose(self.state, 'tel-example-mobile', PHONE)
        request = tracker.telecom_letter(self.state, 'tel-example-mobile')
        self.assertEqual(request['state'], 'draft')
        self.assertIn('not asking you to close my account', request['body'])
        self.assertIn('Phone number I have with you: ' + PHONE, request['body'])
        self.assertIn('CPNI', request['body'])
        self.assertNotIn(templates.BROKER_ASK, request['body'])
        self.assertIs(tracker.telecom_letter(self.state, 'tel-example-mobile'), request, 'asked once')
        # no other company gets a letter because of it
        self.assertEqual({r['broker'] for r in self.state['requests'].values()}, {'tel-example-mobile'})

    def test_a_canadian_carrier_letter_has_no_us_terms(self):
        self.assertNotIn('CPNI', templates.tel_keep({'only': ['canada_other', 'quebec']}))
        self.assertIn('CPNI', templates.tel_keep({'only': sorted(laws.US_PLACES)}))

    def test_a_carrier_with_no_privacy_email_gets_a_form_sheet_with_a_fill_bookmark(self):
        self.carriers()
        telecom.choose(self.state, 'tel-example-wireless', PHONE)
        request = tracker.telecom_letter(self.state, 'tel-example-wireless')
        self.assertTrue(records.form_waiting(request))
        self.assertIn('Keep my account and service', request['body'])
        page = Path(pages.write_forms_page(self.state)).read_text(encoding='utf-8')
        self.assertIn('It needs:</b> the account owner&#x27;s name and ZIP code.', page)
        self.assertIn('data-copy="' + PHONE + '">Copy phone', page)
        self.assertIn('Fill with my details', page)

    def test_the_fill_bookmark_carries_only_your_details_and_each_number_only_to_its_carrier(self):
        self.carriers()
        self.state['profile']['name'] = 'Avery "Ace" O\'Exampleton 100%'
        telecom.choose(self.state, 'tel-example-wireless', PHONE)
        link = pages.fill_link(self.state)
        self.assertTrue(link.startswith('javascript:'))
        self.assertNotRegex(link[len('javascript:'):], r'[\s"\'<>]', 'every character that could end the link or the page is encoded')
        script = urllib.parse.unquote(link[len('javascript:'):])
        details = json.loads(re.search(r'\}\)\((\{.*\})\)$', script).group(1))
        self.assertEqual(details['phones'], {'wireless.example': PHONE})
        self.assertEqual(details['name'], self.state['profile']['name'])
        self.assertEqual((details['first'], details['last']), ('Avery "Ace" O\'Exampleton', '100%'))
        self.assertNotIn('submit()', script)
        self.assertNotIn('click()', script)

    def test_a_carrier_that_is_not_yours_loses_what_has_not_gone_out(self):
        self.carriers()
        telecom.choose(self.state, 'tel-example-mobile')
        ref = tracker.telecom_letter(self.state, 'tel-example-mobile')['ref']
        telecom.choose(self.state, 'tel-example-mobile', drop=True)
        self.assertNotIn(ref, self.state['requests'])
        self.assertEqual(self.state['telecom'], {})

    def test_cli_and_mcp(self):
        self.carriers()
        storage.save(self.state)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(cli.main(['telecom']), 0)
        self.assertIn('Example Mobile (also Sample Talk)', out.getvalue())
        self.assertIn('Not on the list yet: Example Refused (its pages refused automated readers).', out.getvalue())
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(cli.main(['telecom', 'sample talk', '--phone', PHONE]), 0)
        self.assertIn('Example Mobile is yours.', out.getvalue())
        self.assertIn('is written to privacy@mobile.example', out.getvalue())
        self.assertIn('Turn off the ad program while signed in.', out.getvalue())
        out = mcp_server.call_tool('fdb_telecom', {'text': 'Example Wireless'})
        self.assertIn('forms_page', out)
        self.assertTrue([row for row in out['carriers'] if row['name'] == 'Example Wireless' and row['yours'] and row['form']])
        out = mcp_server.call_tool('fdb_telecom', {'text': 'Example Wireless', 'drop': 'yes'})
        self.assertNotIn('tel-example-wireless', storage.load()['telecom'])


class BellEndToEndTests(FdbCase):
    """Bell, from the list as shipped, the whole way: named by mistake with letters --match, chosen, written, sent from your
    own mailbox, chased when it goes quiet, and settled by its opt-out reply. The mail servers are stand-ins: nothing leaves."""

    def setUp(self):
        super().setUp()
        registry.TEL_LIST = self.telecom
        person.set_profile(self.state, 'Avery Exampleton', 'avery@example.com', 'Sampleville', 'ON', 'Canada', 'canada_other')
        roster.take(self.state, registry.read_more())
        storage.save(self.state)
        self.bell = self.state['brokers']['tel-bell']['email']  # as the list has it, read on Bell's own page
        servers = {'FDB_SMTP_HOST': 'smtp.example.com', 'FDB_IMAP_HOST': 'imap.example.com'}
        self.mail_env = mock.patch.dict(os.environ, servers)
        self.mail_env.start()
        self.addCleanup(self.mail_env.stop)
        os.environ.pop('FDB_IMAP_FOLDERS', None)

    def cli(self, *words):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(cli.main(list(words)), 0)
        return out.getvalue()

    def send(self):
        seen, server, no_wait = self.mail_server()
        state = storage.load()
        with server, no_wait:
            tracker.send_all(state, 20, 'app-password-for-test')
        storage.save(state)
        return seen['messages']

    def mailbox(self, messages):
        class Mailbox:
            def __init__(self, host, ssl_context=None):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *problem):
                return False

            def login(self, user, password):
                pass

            def select(self, folder, readonly=False):
                return 'OK', [b'1']

            def search(self, charset, *criteria):
                return 'OK', [b' '.join(sorted(messages))]

            def fetch(self, number, what):
                if what.startswith('(INTERNALDATE'):
                    return imap_heads(messages, number)
                return 'OK', [(b'x', messages[number]), b')']

        return Mailbox

    def test_bell_opt_out_end_to_end(self):
        # Naming Bell in letters writes nothing to it: it says how to choose it.
        out = self.cli('letters', '--match', 'bell')
        self.assertIn('Bell is a phone company. It is written to only once you say it is yours, with the number you have with it: telecom "Bell"', out)
        self.assertEqual(storage.load()['requests'], {})

        # Chosen, with the number Bell finds the account by: one letter, to the address and subject Bell's own page gives.
        out = self.cli('telecom', 'Bell', '--phone', PHONE)
        state = storage.load()
        (ref, request), = state['requests'].items()
        self.assertIn('Letter ' + ref + ' is written to ' + self.bell + '.', out)
        self.assertIn('https://www.bell.ca/tailoredmarketing', out)
        self.assertIn('consenthub.utiq.com', out)
        self.assertEqual((request['broker'], request['law'], request['subject']), ('tel-bell', 'pipeda', 'Advertising IDs Opt-out [' + ref + ']'))

        # Sent from your own mailbox.
        sent = self.send()
        self.assertEqual(len(sent), 1)
        letter = sent[0]
        self.assertEqual((letter['From'], letter['To'], letter['Subject']), ('avery@example.com', self.bell, 'Advertising IDs Opt-out [' + ref + ']'))
        body = letter.get_content()
        for words in ('Personal Information Protection and Electronic Documents Act', 'not asking you to close my account, end my service',
                      'Do not use my call records, my location', 'Phone number I have with you: ' + PHONE, 'Reference ' + ref):
            self.assertIn(words, body)
        self.assertNotIn('CPNI', body, 'a US term')
        request = storage.load()['requests'][ref]
        self.assertEqual(request['state'], 'sent')
        self.assertEqual(request['due_at'] - request['sent_at'], laws.DEADLINE_DAYS['pipeda'] * clock.DAY)
        self.assertIn('Already asked: ' + ref + ' (sent, waiting).', self.cli('telecom', 'Bell'))

        # Bell goes quiet past the 30 days: one reminder, in the same thread, to the same address.
        state = storage.load()
        state['requests'][ref]['due_at'] = clock.now() - 1
        reminders = tracker.chase(state)['reminders']
        storage.save(state)
        self.assertEqual([(r['to'], r['subject']) for r in reminders], [(self.bell, 'Re: Advertising IDs Opt-out [' + ref + ']')])
        self.assertEqual([m['Subject'] for m in self.send()], ['Re: Advertising IDs Opt-out [' + ref + ']'])

        # Bell answers that the opt-out is done: that is everything a phone company was asked for, so it is settled.
        answer = EmailMessage()
        answer['From'], answer['Subject'], answer['Message-ID'] = 'Bell Privacy <' + self.bell + '>', 'RE: Advertising IDs Opt-out [' + ref + ']', '<answer@bell.example>'
        answer.set_content('Your opt-out request has been processed.')
        state = storage.load()
        found = inbound.inbox(state, 'app-password-for-test', self.mailbox({b'1': bytes(answer)}))
        self.assertEqual([(item['ref'], item['kind'], item['meaning']) for item in found], [(ref, 'suppressed', replies.TEL_OPTED_OUT)])
        request = state['requests'][ref]
        self.assertEqual(request['state'], 'suppressed')
        self.assertFalse(tracker.waiting_for_reply(request))
        self.assertEqual(tracker.request_states(state)[ref], 'they say opted out')
        request['due_at'] = clock.now() - 1
        self.assertEqual(tracker.chase(state), {'reminders': [], 'complaints': []}, 'nothing more to ask Bell')

    def test_a_broker_opt_out_still_waits_for_deletion(self):
        """What settles Bell does not settle a data broker: its letter asked for deletion too."""
        self.assertTrue(tracker.waiting_for_reply({'broker': 'broker-1', 'state': 'suppressed'}))
        self.assertFalse(tracker.waiting_for_reply({'broker': 'tel-bell', 'state': 'suppressed'}))
        self.assertFalse(tracker.waiting_for_reply({'broker': 'broker-1', 'state': 'suppressed', 'via': 'form'}))
