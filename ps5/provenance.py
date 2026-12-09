"""Build inputs and digest helpers shared by the builder and stager."""
import hashlib,pathlib,subprocess,json
P=pathlib.Path(__file__).resolve().parent
ROOT=P.parent
CODE={'.rs','.c','.cpp','.h','.toml','.json','.py','.sh','.cmake','.lock','.tsv'}
def sha(path):
 with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
# A builder bundle is no git checkout: ps5/bundle.json, written when it was packed,
# lists the files of the commit it was packed from and the recompiler's revision.
BUNDLE=P/'bundle.json'
def bundle():return json.loads(BUNDLE.read_text()) if BUNDLE.is_file() and not (ROOT/'.git').exists() else None
def source_files():
 packed=bundle()
 if packed:names=packed['files']
 else:names=sorted({n.decode() for n in subprocess.check_output(['git','ls-files','-c','-o','--exclude-standard','-z'],cwd=ROOT).split(b'\0') if n})
 return {name:sha(ROOT/name) for name in names
         if (ROOT/name).is_file() and pathlib.Path(name).suffix in CODE}
def recompiler():
 packed=bundle()
 return packed['recompiler'] if packed else subprocess.check_output(['git','-C',str(ROOT/'XenonRecomp-rs'),'rev-parse','HEAD'],text=True).strip()
def inputs(diagnostics=False,automation=False):
 return {'native_diagnostics':diagnostics,'native_automation':automation,'sources':source_files(),'guest_pe_sha256':sha(ROOT/'mw2/default_mp.pe'),
         'guest_xex_sha256':sha(ROOT/'mw2/default_mp.xex'),
         'upstream':json.loads((P/'dependencies.lock.json').read_text())['upstream'],
         'recompiler':recompiler()}
def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()
