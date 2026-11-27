"""Type key sequences into a librime session and print the candidates.

    python rime_console.py <librime.so> <shared_dir> <user_dir> <schema_id> <keys>...
"""
import ctypes as C
import sys

lib_path, shared, user, schema, *inputs = sys.argv[1:]
lib = C.CDLL(lib_path)


class Traits(C.Structure):
    _fields_ = [('data_size', C.c_int), ('shared_data_dir', C.c_char_p), ('user_data_dir', C.c_char_p),
                ('distribution_name', C.c_char_p), ('distribution_code_name', C.c_char_p),
                ('distribution_version', C.c_char_p), ('app_name', C.c_char_p), ('modules', C.c_void_p),
                ('min_log_level', C.c_int), ('log_dir', C.c_char_p), ('prebuilt_data_dir', C.c_char_p),
                ('staging_dir', C.c_char_p)]


class Candidate(C.Structure):
    _fields_ = [('text', C.c_char_p), ('comment', C.c_char_p), ('reserved', C.c_void_p)]


class Context(C.Structure):
    _fields_ = [('data_size', C.c_int),
                ('length', C.c_int), ('cursor_pos', C.c_int), ('sel_start', C.c_int), ('sel_end', C.c_int),
                ('preedit', C.c_char_p),
                ('page_size', C.c_int), ('page_no', C.c_int), ('is_last_page', C.c_int),
                ('highlighted', C.c_int), ('num_candidates', C.c_int), ('candidates', C.POINTER(Candidate)),
                ('select_keys', C.c_char_p), ('commit_text_preview', C.c_char_p), ('select_labels', C.c_void_p)]


traits = Traits()
traits.data_size = C.sizeof(Traits) - C.sizeof(C.c_int)
traits.shared_data_dir = shared.encode()
traits.user_data_dir = user.encode()
traits.distribution_name = b'test'
traits.distribution_code_name = b'test'
traits.distribution_version = b'0'
traits.app_name = b'rime.test'
traits.min_log_level = 2
traits.log_dir = b''
# The function table of rime_api.h, by position.
SETUP, INITIALIZE, FINALIZE, START_MAINTENANCE, JOIN_MAINTENANCE = 0, 2, 3, 4, 6
CREATE_SESSION, CLEAR_COMPOSITION, GET_CONTEXT, FREE_CONTEXT, SELECT_SCHEMA, SIMULATE_KEYS = 13, 20, 23, 24, 34, 47
lib.rime_get_api.restype = C.c_void_p
table = C.cast(lib.rime_get_api() + C.sizeof(C.c_void_p), C.POINTER(C.c_void_p))


def call(index, restype, *args):
    return C.CFUNCTYPE(restype, *[type(a) for a in args])(table[index])(*args)


call(SETUP, None, C.pointer(traits))
call(INITIALIZE, None, C.pointer(traits))
if call(START_MAINTENANCE, C.c_int, C.c_int(1)):
    call(JOIN_MAINTENANCE, None)
session = C.c_size_t(call(CREATE_SESSION, C.c_size_t))
if not call(SELECT_SCHEMA, C.c_int, session, C.c_char_p(schema.encode())):
    sys.exit(f'cannot select {schema}')
for keys in inputs:
    call(CLEAR_COMPOSITION, None, session)
    call(SIMULATE_KEYS, C.c_int, session, C.c_char_p(keys.encode()))
    ctx = Context()
    ctx.data_size = C.sizeof(Context) - C.sizeof(C.c_int)
    call(GET_CONTEXT, C.c_int, session, C.pointer(ctx))
    cands = [ctx.candidates[i].text.decode() + (f'({ctx.candidates[i].comment.decode()})' if ctx.candidates[i].comment else '')
             for i in range(ctx.num_candidates)]
    print(f'{keys}\t[{(ctx.preedit or b"").decode()}]\t{" ".join(cands)}')
    call(FREE_CONTEXT, C.c_int, C.pointer(ctx))
call(FINALIZE, None)
