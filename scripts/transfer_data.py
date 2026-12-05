"""Transferência privada opt-in de bancos SQLite e mídias autorizadas, sem segredos."""
import argparse
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import socket
import sqlite3
import tempfile
import zipfile
from dotenv import dotenv_values

def backup(source, dest):
    source=Path(source).resolve()
    if not source.is_file():raise ValueError('Banco de origem não encontrado.')
    src=sqlite3.connect(source.as_uri()+'?mode=ro',uri=True)
    try:
        dst=sqlite3.connect(dest)
        try:src.backup(dst)
        finally:dst.close()
    finally:src.close()

def export_package(main_db,collector_db,uploads,collector_dir,archive):
    archive=Path(archive).resolve();uploads=Path(uploads).resolve();collector_dir=Path(collector_dir).resolve()
    if archive.exists():raise ValueError('Destino de exportação já existe; não será sobrescrito.')
    archive.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='salvador-export-',dir=archive.parent) as temp:
        root=Path(temp);backup(main_db,root/'main.db');backup(collector_db,root/'collector.db')
        main=sqlite3.connect(root/'main.db');col=sqlite3.connect(root/'collector.db')
        try:
            if main.execute("SELECT count(*) FROM jobs WHERE status IN ('queued','processing')").fetchone()[0]:raise ValueError('Há análises em andamento; aguarde sua conclusão antes de exportar.')
            def move_references(db,table,column,source_root,kind,discarded=False):
                query=f'SELECT rowid,"{column}"'+(',status' if discarded else '')+f' FROM "{table}" WHERE "{column}" IS NOT NULL'
                for row in db.execute(query).fetchall():
                    rowid,old=row[0],row[1]; source=Path(old).resolve()
                    if not source.is_relative_to(source_root):raise ValueError(f'Mídia de {table} fora do diretório autorizado; exportação cancelada.')
                    relative=PurePosixPath('media',kind,*source.relative_to(source_root).parts)
                    target=root.joinpath(*relative.parts)
                    if not (discarded and row[2]=='discarded'):
                        if not source.is_file():raise ValueError(f'Mídia de {table} indisponível; exportação cancelada.')
                        target.parent.mkdir(parents=True,exist_ok=True)
                        if not target.exists():shutil.copyfile(source,target)
                    db.execute(f'UPDATE "{table}" SET "{column}"=? WHERE rowid=?',(str(relative),rowid))
            move_references(main,'evidence','image_path',uploads,'uploads')
            move_references(main,'videos','path',uploads,'uploads')
            move_references(col,'captures','file',collector_dir,'collector',True)
            col.execute("UPDATE sessions SET status='closed',token_hash=NULL,code_hash='' WHERE 1=1")
            main.commit();col.commit()
        finally:main.close();col.close()
        (root/'manifest.json').write_text(json.dumps({'format':'salvador-private-transfer','version':1}),encoding='utf8')
        with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED) as z:
            for f in root.rglob('*'):
                if f.is_file():z.write(f,f.relative_to(root).as_posix())
    return archive

def import_package(archive,target):
    target=Path(target).resolve()
    if target.exists():raise ValueError('Destino já existe; não será sobrescrito.')
    target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='salvador-import-',dir=target.parent) as temp:
        stage=Path(temp)/'data';stage.mkdir()
        with zipfile.ZipFile(archive) as z:
            for info in z.infolist():
                p=PurePosixPath(info.filename)
                if p.is_absolute() or '..' in p.parts or '\\' in info.filename or ':' in info.filename or not p.parts or (p.parts[0] not in ('main.db','collector.db','manifest.json','media')):raise ValueError('Arquivo de transferência contém caminho inválido.')
                if not info.is_dir():
                    dest=stage.joinpath(*p.parts);dest.parent.mkdir(parents=True,exist_ok=True)
                    with z.open(info) as source,dest.open('xb') as out:shutil.copyfileobj(source,out)
        manifest=json.loads((stage/'manifest.json').read_text(encoding='utf8'))
        if manifest!={'format':'salvador-private-transfer','version':1}:raise ValueError('Formato de transferência não reconhecido.')
        main=sqlite3.connect(stage/'main.db');col=sqlite3.connect(stage/'collector.db')
        try:
            def rewrite(db,table,column,kind,discarded=False):
                query=f'SELECT rowid,"{column}"'+(',status' if discarded else '')+f' FROM "{table}" WHERE "{column}" IS NOT NULL'
                for row in db.execute(query).fetchall():
                    rel=PurePosixPath(row[1]);prefix=('media',kind)
                    if rel.parts[:2]!=prefix or '..' in rel.parts or '\\' in row[1] or rel.is_absolute():raise ValueError('Referência de mídia inválida.')
                    file=stage.joinpath(*rel.parts)
                    if not (discarded and row[2]=='discarded') and not file.is_file():raise ValueError('Mídia referenciada ausente.')
                    db.execute(f'UPDATE "{table}" SET "{column}"=? WHERE rowid=?',(str(target.joinpath(*rel.parts)),row[0]))
            rewrite(main,'evidence','image_path','uploads');rewrite(main,'videos','path','uploads');rewrite(col,'captures','file','collector',True)
            main.commit();col.commit()
        finally:main.close();col.close()
        (stage/'media'/'uploads').mkdir(parents=True,exist_ok=True);(stage/'media'/'collector').mkdir(parents=True,exist_ok=True)
        shutil.move(str(stage/'collector.db'),str(stage/'media'/'collector'/'collector.db'))
        shutil.move(str(stage),str(target))
    return target

def main():
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    exp=sub.add_parser('export');exp.add_argument('archive');exp.add_argument('--include-authorized-media',action='store_true',required=True)
    imp=sub.add_parser('import');imp.add_argument('archive');imp.add_argument('target')
    args=parser.parse_args()
    if Path(args.archive).resolve().is_relative_to(Path.cwd().resolve()):raise SystemExit('O arquivo privado deve ficar fora do diretório do projeto.')
    if args.command=='import' and Path(args.target).resolve().is_relative_to(Path.cwd().resolve()):raise SystemExit('Importe os dados privados para fora do diretório do projeto.')
    if args.command=='export':
        for port in (8002,8003):
            with socket.socket() as sock:
                sock.settimeout(0.5)
                if sock.connect_ex(('127.0.0.1',port))==0:raise SystemExit('Encerre backend e coletor antes da exportação para garantir consistência entre os bancos e as mídias.')
        env=dotenv_values('.env');url=os.getenv('DATABASE_URL') or env.get('DATABASE_URL') or 'sqlite:///./salvador.db'
        if not url.startswith('sqlite:///'):raise SystemExit('Exportação suporta apenas SQLite local.')
        collector=os.getenv('COLLECTOR_DIR') or env.get('COLLECTOR_DIR') or './collector_data';uploads=os.getenv('UPLOAD_DIR') or env.get('UPLOAD_DIR') or './uploads'
        print('Arquivo privado criado em:',export_package(url[len('sqlite:///'):],Path(collector)/'collector.db',uploads,collector,args.archive))
    else:
        root=import_package(args.archive,args.target)
        print('Dados importados em:',root)
        print('Configure no .env local, mantendo a chave existente:')
        print('DATABASE_URL="sqlite:///'+(root/'main.db').as_posix()+'"')
        print('UPLOAD_DIR="'+(root/'media/uploads').as_posix()+'"')
        print('COLLECTOR_DIR="'+(root/'media/collector').as_posix()+'"')
        print('O coletor importado fica encerrado; gere novos códigos de pareamento.')
if __name__=='__main__':main()
