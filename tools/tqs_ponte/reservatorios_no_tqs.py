"""RS.5: roda reservatórios na calculadora do TQS (Reservatórios, V26) sem abrir janela, pelos programas dela. Roda NO
NOTEBOOK, com o Python de lá; grava só em pastas `RS-…` de um edifício `EST-…`.

    python reservatorios_no_tqs.py C:\\TQS\\EST-<edifício>\\Tipo ENT1 ENT2 SEM1 APO2 SUS1

Pré-requisitos no edifício: um reservatório qualquer já criado pela tela (dá o `ESPECIAIS\\GEORES.DAT` e o `EDIFICIO.PAV`) e
o `CRESCRIT.DAT` na raiz. Sequência, sempre com a pasta do caso como corrente: CRESERGRID, CRESERP GEORES, PORTMIX /TP
GEORES.por, FSOLVER GEORES.POR, CRESERDIM GEORES (55 s com duas células), CRESDESF GEORES e CRESDES GEORES. Saem o
RESERV.LST (esforços e As), o RSERVENT.LST (cargas), o DESARMRES.DAT (barras) e os desenhos ARMPAR*, ARMFUNDO, ARMTAMPA e
FORESERV.DWG. Os resultados não vão para o repositório: ficam na pasta privada do projeto.

Armadilhas: o lençol e o nível da tampa entram em METROS (o resto da geometria em cm); lençol 0 é água no nível do
terreno, e sem água é um valor negativo (−10). CRESERP sem o argumento GEORES sai sem gravar nada e sem avisar.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

EXEC = r"C:\TQSW\EXEC"
CAMPOS = ("cel tipo X Y H cel1 defas et ef lim4 mx my ax ay lx1 lx2 ly na qt qf lencol sadm crv borda hb eb gama K qs niv "
          "e1 e2 e3 e4 e5 e6 e7 tarja").split()
INTEIROS = {"cel", "tipo", "lim4", "borda", "tarja"}
# enterrado, 1 célula de 3,00 × 3,00 (tipo −1; 1 = apoiado; 0 = suspenso)
BASE = dict(cel=1, tipo=-1, X=340, Y=340, H=265, defas=0, et=15, ef=20, lim4=1, mx=20, my=20, ax=60, ay=60, lx1=120, ly=120,
            na=215, qt=.5, qf=1.0, lencol=-10, sadm=1.5, crv=1.0, gama=2.0, K=.5, qs=.5, niv=0, e1=20, e2=20, e3=20, e4=20)
DUAS = dict(cel=2, X=660, Y=400, cel1=300, lx2=540, e5=20, e6=20, e7=20)
APOIADO = dict(H=250, et=12, defas=5, na=198)
CASOS = {"ENT1": BASE, "ENT2": {**BASE, **DUAS}, "SEM1": {**BASE, **APOIADO, "niv": 1.25},
         "APO2": {**BASE, **APOIADO, **DUAS, "tipo": 1}, "SUS1": {**BASE, "tipo": 0, "H": 220, "et": 12, "defas": 5, "na": 168}}
CRITERIOS = {"Fck do Concreto": 30.0, "Cobrimento superior de parede": 4.5, "Limite máximo de abertura": 0.2,
             "Verifica abertura de fissuras": 0}


def _gravar(caminho: str, linhas: list[str]) -> None:
    with open(caminho, "w", encoding="cp1252", newline="") as f:
        f.write("\r\n".join(linhas) + "\r\n")


def _linhas(caminho: str) -> list[str]:
    with open(caminho, encoding="cp1252") as f:
        return [x for x in f.read().splitlines() if x.strip()]


def preparar(pavimento: str, nome: str, valores: dict) -> str:
    """A pasta do caso, com a geometria e os critérios."""
    pasta = os.path.join(pavimento, "RS-" + nome)
    os.makedirs(pasta, exist_ok=True)
    modelo = os.path.join(pavimento, "ESPECIAIS")
    shutil.copy(os.path.join(modelo, "EDIFICIO.PAV"), pasta)
    geo = _linhas(os.path.join(modelo, "GEORES.DAT"))[:42] + ["      1  $ Emite tarja para abertura nao verificada - 1:sim"]
    for i, campo in enumerate(CAMPOS):
        x = valores.get(campo, 0)
        geo[5 + i] = (f"{int(x):7d}" if campo in INTEIROS else f"{x:7.2f}") + geo[5 + i][7:]
    _gravar(os.path.join(pasta, "GEORES.DAT"), geo)
    crit = _linhas(os.path.join(os.path.dirname(pavimento), "CRESCRIT.DAT"))
    for rotulo, x in CRITERIOS.items():
        i = next(i for i, linha in enumerate(crit) if rotulo in linha)
        crit[i] = (f"{x:13d}" if isinstance(x, int) else f"{x:13.3f}") + "    " + crit[i][crit[i].index("$"):]
    _gravar(os.path.join(pasta, "CRESCRIT.DAT"), crit)
    return pasta


def rodar(pasta: str) -> None:
    """Os programas em ordem, sem janela; um que passe do limite é encerrado e avisado."""
    for limite, *args in ((40, r"CRESERGRID.EXE"), (40, r"CRESERP.EXE", "GEORES"), (40, r"X64\PORTMIX.EXE", "/TP", "GEORES.por"),
                          (40, r"X64\FSOLVER.EXE", "GEORES.POR"), (110, r"CRESERDIM.EXE", "GEORES"),
                          (15, r"CRESDESF.EXE", "GEORES"), (15, r"X64\CRESDES.EXE", "GEORES")):
        try:
            r = subprocess.run([os.path.join(EXEC, args[0]), *args[1:]], cwd=pasta, stdin=subprocess.DEVNULL,
                               capture_output=True, timeout=limite, creationflags=0x08000000)
            print(os.path.basename(pasta), args[0], r.returncode)
        except subprocess.TimeoutExpired:
            print(os.path.basename(pasta), args[0], "passou do limite de", limite, "s")


def main() -> None:
    pavimento, nomes = os.path.abspath(sys.argv[1]), sys.argv[2:] or list(CASOS)
    if not os.path.basename(os.path.dirname(pavimento)).upper().startswith("EST-"):
        raise SystemExit("só em edifícios EST-…")
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(lambda n: rodar(preparar(pavimento, n, CASOS[n])), nomes))


if __name__ == "__main__":
    main()
