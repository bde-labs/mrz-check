import contextlib
import hashlib
import io
import os
import subprocess
import sys
import unittest
from unittest import mock

from mrz_check import cli


USAGE = 'usage: mrz-check <file>\n'
HELP = USAGE + 'Check one saved MRZ data element.\n'
ERROR_HASHES = {
    'unreadable': '6c7671a3105004067f7fedbae1e8e249',
    'too-large': 'cfae5a5ed3d6f1cd8f9b0cff613875c8',
    'bad-char': '28cb02d3cdfee6fee6925c2200b23312',
    'bad-length': '2cb2171f55a9298af15610676dccb6bf',
    'bad-digit': '15c8e0fe8a5e9b30e4c221f30a303f79',
    'bad-check': 'de7b50bd37fe82697068743acd95f631',
}


class CLITests(unittest.TestCase):
    def invoke(self, args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with mock.patch.object(sys, 'argv', ['mrz-check'] + args), contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            status = cli.main()
        return status, stdout.getvalue(), stderr.getvalue()

    def check_usage(self, args):
        with mock.patch.object(cli.os, 'open') as opened:
            self.assertEqual(self.invoke(args), (2, '', USAGE))
            opened.assert_not_called()

    def check_data(self, data, result, digest=None):
        with mock.patch.object(cli.os, 'open', return_value=42) as opened, mock.patch.object(cli.os, 'read', return_value=data) as read, mock.patch.object(cli.os, 'close') as close:
            status, stdout, stderr = self.invoke(['field'])
        opened.assert_called_once_with('field', os.O_RDONLY)
        read.assert_called_once_with(42, 65)
        close.assert_called_once_with(42)
        self.assertEqual(stderr, '')
        if result == 'pass':
            field = data[:-1] if data.endswith(b'\n') else data
            self.assertEqual((status, stdout), (0, 'mrz ' + field.decode('ascii') + '\n'))
            self.assertEqual(hashlib.md5(stdout.encode()).hexdigest(), digest)
        else:
            self.assertEqual((status, stdout), (1, 'error ' + result + '\n'))
            self.assertEqual(hashlib.md5(stdout.encode()).hexdigest(), ERROR_HASHES[result])

    def test_zero_args_usage(self): self.check_usage([])
    def test_two_args_usage(self): self.check_usage(['one', 'two'])
    def test_help_plus_path_is_usage(self): self.check_usage(['--help', 'field'])
    def test_h_plus_path_is_usage(self): self.check_usage(['-h', 'field'])
    def test_unknown_flag_usage(self): self.check_usage(['--version'])
    def test_double_dash_usage(self): self.check_usage(['--'])
    def test_dash_help_word_usage(self): self.check_usage(['-help'])
    def test_newline_in_flag_one_line(self): self.check_usage(['-bad\nargument'])
    def test_help_h_exact(self): self.assertEqual(self.invoke(['-h']), (0, HELP, ''))
    def test_help_long_exact(self): self.assertEqual(self.invoke(['--help']), (0, HELP, ''))
    def test_help_columns_20(self):
        with mock.patch.object(os, 'environ', {'COLUMNS': '20'}):
            self.assertEqual(self.invoke(['--help']), (0, HELP, ''))
    def test_help_columns_80(self):
        with mock.patch.object(os, 'environ', {'COLUMNS': '80'}):
            self.assertEqual(self.invoke(['--help']), (0, HELP, ''))
    def test_filename_dash_opened(self):
        with mock.patch.object(cli.os, 'open', return_value=42) as opened, mock.patch.object(cli.os, 'read', return_value=b'5207273\n'), mock.patch.object(cli.os, 'close'):
            self.assertEqual(self.invoke(['-']), (0, 'mrz 5207273\n', ''))
        opened.assert_called_once_with('-', os.O_RDONLY)
    def test_empty_path_unreadable(self): self.assertEqual(self.invoke(['']), (1, 'error unreadable\n', ''))
    def test_missing_path_unreadable(self): self.assertEqual(self.invoke(['missing-field']), (1, 'error unreadable\n', ''))
    def test_directory_unreadable(self): self.assertEqual(self.invoke(['samples']), (1, 'error unreadable\n', ''))
    def test_permission_unreadable(self):
        with mock.patch.object(cli.os, 'open', side_effect=PermissionError):
            self.assertEqual(self.invoke(['field']), (1, 'error unreadable\n', ''))
    def check_read_error(self, error):
        with mock.patch.object(cli.os, 'open', return_value=42), mock.patch.object(cli.os, 'read', side_effect=error) as read, mock.patch.object(cli.os, 'close') as close:
            self.assertEqual(self.invoke(['field']), (1, 'error unreadable\n', ''))
        read.assert_called_once_with(42, 65)
        close.assert_called_once_with(42)
    def test_read_oserror_unreadable(self): self.check_read_error(OSError())
    def test_read_isadir_unreadable(self): self.check_read_error(IsADirectoryError(21, 'directory'))
    def test_module_clean(self): self.check_process(['-m', 'mrz_check', 'samples/clean.txt'], 0, 'mrz 5207273\n')
    def test_cli_module_clean(self): self.check_process(['-m', 'mrz_check.cli', 'samples/clean.txt'], 0, 'mrz 5207273\n')
    def test_import_does_not_run(self): self.check_process(['-c', 'import mrz_check.cli'], 0, '')
    def test_failing_sample(self):
        with open('samples/failing.txt', 'rb') as source:
            self.assertEqual(source.read(), b'5207274\n')
        self.check_process(['-m', 'mrz_check', 'samples/failing.txt'], 1, 'error bad-check\n')
        self.assertEqual(hashlib.md5(b'error bad-check\n').hexdigest(), ERROR_HASHES['bad-check'])
    def test_clean_sample_bytes(self):
        with open('samples/clean.txt', 'rb') as source:
            self.assertEqual(source.read(), b'5207273\n')
    def check_process(self, args, status, stdout):
        result = subprocess.run([sys.executable, '-B'] + args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (status, stdout.encode(), b''))


CASES = [
    ('65_a_too_large', b'A'*65, 'too-large', None),
    ('valid_prefix_65_too_large', b'5207273'+b'A'*58, 'too-large', None),
    ('64_lower_lf_too_large', b'a'*64+b'\n', 'too-large', None),
    ('single_read_65', b'A'*65, 'too-large', None),
    ('64_lower_bad_char', b'a'*64, 'bad-char', None),
    ('63_lower_lf_bad_char', b'a'*63+b'\n', 'bad-char', None),
    ('64_upper_bad_digit', b'A'*64, 'bad-digit', None),
    ('space_bad_char', b'5207 273', 'bad-char', None),
    ('lower_body_bad_char', b'ab2134<<<5', 'bad-char', None),
    ('hyphen_bad_char', b'AB-2134<<5', 'bad-char', None),
    ('tab_bad_char', b'5207273\t', 'bad-char', None),
    ('cr_bad_char', b'5207273\r', 'bad-char', None),
    ('crlf_bad_char', b'5207273\r\n', 'bad-char', None),
    ('second_lf_bad_char', b'5207273\n\n', 'bad-char', None),
    ('second_record_bad_char', b'5207273\n5207274', 'bad-char', None),
    ('nul_bad_char', b'5207273'+bytes([0]), 'bad-char', None),
    ('fullwidth_digit_bad_char', '１'.encode(), 'bad-char', None),
    ('en_dash_bad_char', '520–7273'.encode(), 'bad-char', None),
    ('trailing_space_bad_char', b'5207273 ', 'bad-char', None),
    ('gt_bad_char', b'AB2134>>>5', 'bad-char', None),
    ('lower_check_bad_char', b'520727x', 'bad-char', None),
    ('short_lower_bad_char', b'a', 'bad-char', None),
    ('empty_bad_length', b'', 'bad-length', None),
    ('lone_lf_bad_length', b'\n', 'bad-length', None),
    ('lone_digit_bad_length', b'5', 'bad-length', None),
    ('lone_letter_bad_length', b'A', 'bad-length', None),
    ('lone_filler_bad_length', b'<', 'bad-length', None),
    ('letter_check_bad_digit', b'520727A', 'bad-digit', None),
    ('filler_check_bad_digit', b'520727<', 'bad-digit', None),
    ('z_check_bad_digit', b'520727Z', 'bad-digit', None),
    ('date_pass', b'5207273\n', 'pass', '51da39e07cf2454d5c48da6cf76fe46d'),
    ('date_without_lf', b'5207273', 'pass', '51da39e07cf2454d5c48da6cf76fe46d'),
    ('date_wrong_digit', b'5207274', 'bad-check', None),
    ('complement_fails', b'5207277', 'bad-check', None),
    ('document_pass', b'AB2134<<<5\n', 'pass', 'ab14b4561eb899b10bda67a0eb315a80'),
    ('document_wrong', b'AB2134<<<6', 'bad-check', None),
    ('remainder_0_passes', b'00', 'pass', 'a8eb7459b6cffa4667ff03c7fdf39fb7'),
    ('remainder_9_passes', b'79', 'pass', 'c4db0cd13bf36c753f9042576611de16'),
    ('letter_a_passes', b'A0', 'pass', 'ddab78bbfb7b801b8540abc1db65babf'),
    ('letter_z_passes', b'Z5', 'pass', '181af81206356ecbf731fc4deac60b42'),
    ('filler_zero_passes', b'<0', 'pass', '7606ea3f5497384accde4855cc7a29b9'),
    ('three_fillers_pass', b'<<<0', 'pass', 'a352aa68644a373bfc114195a7fdb8b0'),
    ('three_fillers_wrong', b'<<<5', 'bad-check', None),
    ('fourth_weight_passes', b'00017', 'pass', '172c6c44446a4cbb5d41ffcbf42f1c68'),
    ('right_align_fails', b'00011', 'bad-check', None),
    ('nines_pass', b'9999998', 'pass', '5f501d3c57c2799a52be0e907b14df93'),
    ('letter_in_field_passes', b'52A7273', 'pass', 'f5fb25ffcad80a4f6e25d81680f51ad8'),
    ('64_fillers_pass', b'<'*63+b'0', 'pass', '5d4264f76da1f6021003fe5c203f28b0'),
    ('63_fillers_lf_pass', b'<'*62+b'0\n', 'pass', 'd68b8449da0672f1a8010a2e89edace7'),
    ('64_wrong_check', b'<'*63+b'1', 'bad-check', None),
    ('bad_check_hides_input', b'5207274', 'bad-check', None),
    ('document_spaces_bad_char', b'AB2134   5', 'bad-char', None),
]


def make_case(data, result, digest):
    def run(self):
        self.check_data(data, result, digest)
    return run


for name, data, result, digest in CASES:
    setattr(CLITests, 'test_' + name, make_case(data, result, digest))
