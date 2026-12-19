"""Read specific original frames from the audit directory. Verify bytes before saving."""
import argparse,hashlib,json,os,re,shlex,subprocess,zipfile
from pathlib import Path
base=Path(__file__).resolve().parent
with zipfile.ZipFile(base/'evidence.zip') as z:
    hashes={line[66:]:line[:64] for line in z.read('media.sha256').decode().splitlines()}
def frames(select):
    for choice in select:
        if choice in hashes:yield choice;continue
        case,number=choice.split(':')
        assert re.fullmatch('live_R[0-9]{3}_[a-z0-9_]+',case) and int(number)>0
        for rec in json.loads((base/'pictures'/(case+'.json')).read_text())[int(number)-1]:
            yield 'pair/'+rec['file']
def main():
    p=argparse.ArgumentParser()
    p.add_argument('selectors',nargs='+',help='case:pair-index or exact path in media.sha256')
    p.add_argument('--remote-base',default=os.environ.get('QA_ARCHIVE'))
    p.add_argument('--host',default='sjcmc-t2')
    p.add_argument('--output',type=Path,default=base/'originals')
    args=p.parse_args()
    if not args.remote_base or not re.fullmatch('[a-zA-Z0-9_./-]+',args.remote_base):p.error('set QA_ARCHIVE to the remote audit directory')
    if not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_.-]*',args.host):p.error('invalid SSH alias')
    files=list(dict.fromkeys(frames(args.selectors)))
    for path in files:
        assert path in hashes and not Path(path).is_absolute() and '..' not in Path(path).parts
    cmd='cd '+shlex.quote(args.remote_base)+' && tar -cf - -- '+shlex.join(files)
    import tarfile
    with subprocess.Popen(['ssh','-o','BatchMode=yes',args.host,cmd],stdout=subprocess.PIPE) as proc:
        with tarfile.open(fileobj=proc.stdout,mode='r|') as archive:
            for item in archive:
                assert item.name in files and item.isfile() and item.size<32000000
                data=archive.extractfile(item).read()
                assert hashlib.sha256(data).hexdigest()==hashes[item.name]
                dest=args.output/item.name
                assert dest.resolve().is_relative_to(args.output.resolve())
                dest.parent.mkdir(parents=True,exist_ok=True)
                if dest.exists():assert dest.read_bytes()==data
                else:
                    with dest.open('xb') as f:f.write(data)
                files.remove(item.name)
        proc.stdout.read()
        assert proc.wait()==0 and not files
if __name__=='__main__':main()
