import unittest
from email.message import EmailMessage

from fuck_data_brokers import mailtext


class MailTextTests(unittest.TestCase):
    def test_visible_html(self):
        body = mailtext.html_text(
            '<!doctype html><html><head><title>Hidden</title><style>.ExternalClass {width: 100%;}</style>'
            '</head><body><p>Hello &amp; welcome.</p><p>Next<br>line</p>'
            '<script>ignored()</script><div hidden><p>Hidden</p></div>'
            '<!-- comment --><table><tr><td>First</td><td>Second</td></tr></table>'
            '<a href="https://example.org/private">Confirm</a><img src="https://example.org/pixel"></body></html>')
        self.assertIn('Hello & welcome.\n\nNext\nline', body)
        self.assertIn('First Second', body)
        self.assertIn('Confirm', body)
        for technical in ('Hidden', 'ignored', 'comment', 'ExternalClass', 'https://'):
            self.assertNotIn(technical, body)

    def test_healthy_plain_preferred_and_css_plain_falls_back(self):
        msg = EmailMessage()
        msg.set_content('Hello from the plain version.')
        msg.add_alternative('<html><body><p>Hello from HTML.</p></body></html>', subtype='html')
        self.assertEqual(mailtext.visible_body(msg), ('Hello from the plain version.', False))
        msg.get_body(('plain',)).set_content('/* Client-specific Styles */ #outlook a {padding: 0; width: 100%}')
        self.assertEqual(mailtext.visible_body(msg), ('Hello from HTML.', False))

    def test_only_technical_content_not_a_reply(self):
        msg = EmailMessage()
        msg.set_content('<html><head><style>.ExternalClass {width: 100%}</style></head></html>', subtype='html')
        self.assertEqual(mailtext.visible_body(msg), ('', True))

    def test_html_mislabeled_as_plain(self):
        msg = EmailMessage()
        msg.set_content('<html><head><style>.ExternalClass {width: 100%}</style></head><body>Actual message.</body></html>')
        self.assertEqual(mailtext.visible_body(msg), ('Actual message.', False))
