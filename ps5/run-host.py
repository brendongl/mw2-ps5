#!/usr/bin/env python3
"""Bounded headless game run with software Vulkan; never a PS5 performance test."""
import argparse,json,os,pathlib,subprocess,tempfile
P=pathlib.Path(__file__).resolve().parent
ROOT=P.parent
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--label',default='host-run')
parser.add_argument('--seconds',type=int,default=60)
parser.add_argument('--console',default='5:map mp_rust')
parser.add_argument('--input',default='20:a:1,25:a:1,30:a:1')
parser.add_argument('--reliable-input',action='store_true')
parser.add_argument('--dump-every',type=int,default=50)
parser.add_argument('--scale',default='1',choices=['1','2'])
parser.add_argument('--work',type=pathlib.Path,help='Reuse only an earlier test directory to test persistence')
args=parser.parse_args()
assert args.label.replace('-','').replace('_','').isalnum()
assert 1<=args.seconds<=600
work=args.work.resolve() if args.work else pathlib.Path(tempfile.mkdtemp(prefix='mw2-host-run-'))
assert work.is_dir()
frames=work/'frames'/args.label
frames.mkdir(parents=True,exist_ok=True)
env=os.environ.copy()
env.update(MW2_WINDOW='0',MW2_NO_AUDIO='1',MW2_NETWORK='none',MW2_NAME='Player 1',MW2_RUN_SECONDS=str(args.seconds),MW2_REPORT='1',MW2_LOG_TIME='1',MW2_ENGINE_LOG='1',MW2_RENDER='960x540',MW2_SCALE=args.scale,MW2_CONSOLE=args.console,MW2_INPUT_SCRIPT=args.input,MW2_INPUT_RELIABLE='1' if args.reliable_input else '0',MW2_DUMP_FRAMES=str(frames),MW2_DUMP_FRAME_EVERY=str(args.dump_every),VK_ICD_FILENAMES='/usr/share/vulkan/icd.d/lvp_icd.json',LP_NUM_THREADS='3')
log=P/(args.label+'.log')
print('scratch:',work,flush=True)
with log.open('w') as out:
 try:
  proc=subprocess.run([P/'out/host-game/release/mw2',ROOT/'mw2/default_mp.pe',ROOT/'mw2/game'],env=env,cwd=work,stdout=out,stderr=subprocess.STDOUT,timeout=args.seconds+25)
  result={'returncode':proc.returncode,'timeout':False}
 except subprocess.TimeoutExpired:result={'timeout':True}
result.update(scratch=str(work),log=str(log),console_verified=False)
(P/'out'/(args.label+'.json')).write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result));raise SystemExit(124 if result['timeout'] else result['returncode'])
