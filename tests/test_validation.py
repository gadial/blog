import unittest

from generator.jekyll_compat import JekyllProcessor
from generator.markdown_processor import MarkdownProcessor
from generator.validation import validate_post


def warnings(source):
    markdown = JekyllProcessor().process(source)
    return list(validate_post(source, MarkdownProcessor().process(markdown)))


class PostValidationTests(unittest.TestCase):
    def test_dollar_shifting_equations(self):
        source = r"{% equation %}\varphi \$^n{% endequation %} וגם {% equation %}n{% endequation %}"
        self.assertTrue(warnings(source))
        self.assertFalse(warnings(source.replace(r"\$", r"\text{\textdollar}")))

    def test_silent_math_corruption(self):
        for tex in ("a % b", "a &amp; b", "</strong>x", "טקסט רגיל"):
            with self.subTest(tex=tex):
                self.assertTrue(warnings("{% equation %}" + tex + "{% endequation %}"))
        self.assertFalse(warnings(r"$$\begin{aligned}a & = 5\%\end{aligned}$$"))

    def test_prose_and_markup(self):
        for text in ('יותר "סקירתיים"ופחות', r"\textbackslash", r"<\pre>",
                     "{% include youtubePlayer.html %}", "<script>$(foo); $(bar)</script>"):
            with self.subTest(text=text):
                self.assertTrue(warnings(text))
        self.assertFalse(warnings('יותר "סקירתיים" ופחות, חדו"א, ה"משפט" וגם &#36;'))
        self.assertFalse(warnings(r"<code>\textbackslash</code>"))
