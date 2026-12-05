import importlib.util
from pathlib import Path
import sqlite3
import zipfile
import pytest

spec=importlib.util.spec_from_file_location('transfer_data',Path(__file__).resolve().parents[2]/'scripts'/'transfer_data.py')
transfer=importlib.util.module_from_spec(spec);spec.loader.exec_module(transfer)

def test_private_transfer_remaps_paths_and_removes_pairing_tokens(tmp_path):
    source=tmp_path/'source';source.mkdir();uploads=source/'uploads';uploads.mkdir();collector=source/'collector';collector.mkdir()
    (uploads/'e.jpg').write_bytes(b'evidence');(collector/'c.jpg').write_bytes(b'capture')
    db=sqlite3.connect(source/'main.db');db.executescript('CREATE TABLE jobs(status TEXT); CREATE TABLE evidence(image_path TEXT); CREATE TABLE videos(path TEXT);');db.execute('INSERT INTO evidence VALUES(?)',(str(uploads/'e.jpg'),));db.commit();db.close()
    db=sqlite3.connect(collector/'collector.db');db.executescript('CREATE TABLE sessions(status TEXT,token_hash TEXT,code_hash TEXT); CREATE TABLE captures(file TEXT,status TEXT);');db.execute('INSERT INTO sessions VALUES(?,?,?)',('active','sensitive-token-hash','sensitive-code-hash'));db.execute('INSERT INTO captures VALUES(?,?)',(str(collector/'c.jpg'),'pending_review'));db.commit();db.close()
    package=tmp_path/'private.zip';transfer.export_package(source/'main.db',collector/'collector.db',uploads,collector,package)
    target=tmp_path/'new-computer';transfer.import_package(package,target)
    db=sqlite3.connect(target/'main.db');image=db.execute('SELECT image_path FROM evidence').fetchone()[0];db.close();assert Path(image).read_bytes()==b'evidence'
    db=sqlite3.connect(target/'media'/'collector'/'collector.db');image=db.execute('SELECT file FROM captures').fetchone()[0];session=db.execute('SELECT status,token_hash,code_hash FROM sessions').fetchone();db.close()
    assert Path(image).read_bytes()==b'capture' and session==('closed',None,'')
    db=sqlite3.connect(collector/'collector.db');assert db.execute('SELECT status,token_hash FROM sessions').fetchone()==('active','sensitive-token-hash');db.close()
    with pytest.raises(ValueError):transfer.import_package(package,target)
    with pytest.raises(ValueError):transfer.export_package(source/'main.db',collector/'collector.db',uploads,collector,package)

def test_private_import_rejects_path_traversal(tmp_path):
    archive=tmp_path/'bad.zip'
    with zipfile.ZipFile(archive,'w') as z:z.writestr('../escape','bad')
    with pytest.raises(ValueError):transfer.import_package(archive,tmp_path/'dest')
    assert not (tmp_path/'escape').exists()
