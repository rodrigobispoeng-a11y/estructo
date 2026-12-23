"""D-2605/D-2630: grelha NÃO linear completa de um edifício-padrão (EST-…) no TQS, em lote e em segundo plano.

O processamento global do TQS usa o «Cálculo simplificado» na grelha não linear (`ISIMPLIFYPROCGLO` 1 no GRELHANL.DAT: 1
incremento e o α1 em tudo), que não serve para comparar flechas. Esta rodada guarda o arquivo original em --copias, troca o
critério por 0, processa SÓ a grelha não linear (o resto do edifício fica como está) e devolve o arquivo byte a byte. Os
FOR<nnnn>N.* de cada pavimento vão para um zip (formato em docs/inventario/TQS-GRELHA-NL.md).

Recusa edifício que não seja EST-… e critério já alterado (rodada anterior interrompida: devolver a cópia antes).

Uso (Windows, Python com o pacote TQS):
    python grelha_nl_no_tqs.py EST-OP-LAJES [EST-…] --copias PASTA --zip PASTA
"""
from __future__ import annotations

import argparse
import os
import sys
import time
import zipfile
from pathlib import Path

LIGADO, DESLIGADO = b" 1  ISIMPLIFYPROCGLO", b" 0  ISIMPLIFYPROCGLO"
ETAPAS = ("floorPlan floorDraw slabs beams columnsData columns columnsReport gridModel gridDraw gridExtr gridAnalysis "
          "gridBeamsTrnsf gridSlabsTrnsf frameModel frameAnalysis frameBeamsTrnsf frameColumnsTrnsf foundations").split()
EXTENSOES = {".GRE", ".RSX", ".DET", ".LST"}            # e os .R<cc>, um por combinação de serviço


def sem_simplificado(original: bytes) -> bytes:
    """O GRELHANL.DAT com o cálculo completo no processamento global; o resto do arquivo não muda."""
    if original.count(LIGADO) != 1:
        raise SystemExit("GRELHANL.DAT sem o ISIMPLIFYPROCGLO 1 esperado (rodada interrompida?): nada foi alterado")
    return original.replace(LIGADO, DESLIGADO)


def _do_lote(sufixo: str) -> bool:
    return sufixo in EXTENSOES or (sufixo[:2] == ".R" and sufixo[2:].isdigit())


def rodar(nome: str, raiz: Path, copias: Path, destino: Path) -> None:
    from TQS import TQSExec
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from janelas import VigiaDeJanelas
    if not nome.startswith("EST-"):
        raise SystemExit(f"{nome}: só edifícios EST-…")
    pasta = raiz / nome
    crit = pasta / "GRELHANL.DAT"
    original = crit.read_bytes()
    novo = sem_simplificado(original)
    copias.mkdir(parents=True, exist_ok=True)
    (copias / f"GRELHANL-{nome}.DAT").write_bytes(original)
    os.chdir(pasta)                                    # o Job grava o GERENCIADOR.DAT na pasta atual
    t0 = time.time()
    job = TQSExec.Job()
    job.EnterTask(TQSExec.TaskFolder(nome, TQSExec.TaskFolder.FOLDER_FRAMES))
    job.EnterTask(TQSExec.TaskGlobalProc(**dict.fromkeys(ETAPAS, 0), gridNonLinear=1))
    with VigiaDeJanelas(copias / f"JANELAS-{nome}.TXT", segundo_plano=True) as vigia:
        try:
            crit.write_bytes(novo)
            job.Execute()
        finally:
            crit.write_bytes(original)
            print(f"{nome}: critério devolvido: {crit.read_bytes() == original}", flush=True)
    print(f"{nome}: {time.time() - t0:.0f} s; caixas fechadas: {vigia.fechadas}", flush=True)
    destino.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destino / f"{nome}-grelha-nl.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for a in sorted(pasta.rglob("FOR*N.*")):
            if a.stem.upper().endswith("N") and _do_lote(a.suffix.upper()) and a.stat().st_mtime > t0 - 2:
                z.write(a, a.relative_to(raiz).as_posix())
                print(f"  {a.relative_to(pasta)} {a.stat().st_size}", flush=True)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("edificios", nargs="+")
    ap.add_argument("--raiz", type=Path, default=Path(r"C:\TQS"))
    ap.add_argument("--copias", type=Path, required=True)
    ap.add_argument("--zip", type=Path, required=True, dest="destino")
    a = ap.parse_args(argv)
    for nome in a.edificios:
        rodar(nome, a.raiz, a.copias, a.destino)
    print("FIM", flush=True)


if __name__ == "__main__":
    main()
