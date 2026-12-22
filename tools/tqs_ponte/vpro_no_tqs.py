r"""VI.11b2: comanda o V-PRO do TQS (vigas protendidas) por script, em segundo plano, e lê os resultados dele.

A viga entra no V-PRO se foi marcada como protendida, com interface com o V-PRO, no modelo (a ponte `montar_no_tqs.py`
faz isso) e se o edifício é modelo estrutural VI. O `VPRODIM.EXE`, rodado na pasta `VIGAS` do pavimento, grava o
`<nnnn>_VPRO.XML` (geometria e esforços do pórtico) e abre o `VPROTQS.EXE`; salvar grava o `<nnnn>_VPR.DAT`, um XML em
texto com os critérios, os cabos e todos os resultados por seção. Os cabos entram nesse arquivo (a mesma estrutura que
o V-PRO grava) e o programa recalcula ao abrir de novo e salvar.

Uso (no computador do TQS, com o edifício processado):

    python tools/tqs_ponte/vpro_no_tqs.py C:\TQS\EST-<nome>\<pavimento>\VIGAS cabos.json

`cabos.json`: {"V6": [{"nome": "C1", "n": 10, "cordoalha": "CP190 RB 12.7", "pontos": [[x, z, θ], …]}]}, x a partir da
face externa do 1º apoio e z a partir do fundo, em cm; θ em graus. Só grava em edifícios de teste `C:\TQS\EST-…`.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import editor_protendidas as ep  # noqa: E402 (janelas do Windows e a trava dos edifícios de teste)

VPRODIM = r"C:\TQSW\EXEC\X64\VPRODIM.EXE"
AREA_E_FORCA = {"CP190 RB 12.7": (9.9e-5, 149.0), "CP190 RB 15.2": (1.4e-4, 211.0)}     # m², kN (tabela do V-PRO)
BOTAO_SALVAR = "toolStripButton8"


def tendon(cabo: dict, comprimento_cm: float) -> str:
    """O `<Tendon>` do V-PRO (m, kN; ângulo em radianos) para o cabo dado em cm e graus, no eixo da viga em planta."""
    area, pi = AREA_E_FORCA[cabo.get("cordoalha", "CP190 RB 12.7")]
    n = int(cabo["n"])

    def ponto(x, y, teta, dz):
        return f"<TendonPoint><x>{x:.10g}</x><y>{y:.10g}</y><tetaZ>{teta}</tetaZ><dz>{dz}</dz></TendonPoint>"
    elev = "".join(ponto(p[0] / 100.0, p[1] / 100.0, f"{math.radians(p[2] if len(p) > 2 else 0.0):.10g}", "NaN")
                   for p in cabo["pontos"])
    planta = ponto(0.0, 0.0, "NaN", 0.07) + ponto(comprimento_cm / 100.0, 0.0, "NaN", 0.07)
    return (f"<Tendon><name>{cabo['nome']}</name><strands>{cabo.get('cordoalha', 'CP190 RB 12.7')}</strands>"
            f"<prestressedSide>{cabo.get('lado', 'left')}</prestressedSide><strandsNumber>{n}</strandsNumber>"
            f"<ap>{n * area:.10g}</ap><pi>{n * pi:.10g}</pi><spi>{pi / area:.17g}</spi>"
            f"<xyPoints>{elev}</xyPoints><xzPoints>{planta}</xzPoints>"
            "<verticalAnchorPlate>true</verticalAnchorPlate></Tendon>")


def inserir_cabos(texto: str, cabos: dict[str, list[dict]]) -> str:
    """O texto do VPR.DAT com os cabos de cada viga (título → cabos) numa etapa só: PP inteiro e 70 % do fck."""
    partes = re.split(r"(?=<m_element>)", texto)
    feitas = set()
    for i, p in enumerate(partes):
        t = re.search(r"<m_title>([^<]*)</m_title>", p) if p.startswith("<m_element>") else None
        if not t or t.group(1) not in cabos:
            continue
        nome = t.group(1)
        comp = sum(float(v) for v in re.findall(r"<m_lenght>([^<]*)</m_lenght>", re.sub(
            r"<m_support>.*?</m_support>", "", p, flags=re.S)))
        larguras = [float(v) for v in re.findall(r"<m_support>.*?<m_lenght>([^<]*)</m_lenght>.*?</m_support>", p, re.S)]
        total = 100.0 * (comp + (larguras[0] + larguras[-1]) / 2.0)
        lista = "".join(tendon(c, total) for c in cabos[nome])
        nomes = "".join(f"<string>{c['nome']}</string>" for c in cabos[nome])
        fase = (f"<phases><PrestressPhase><ratioATOPRO>1</ratioATOPRO><ratioFck>0.7</ratioFck><listTendons>{nomes}"
                "</listTendons></PrestressPhase></phases>")
        p, a = re.subn(r"<tendons\s*/>|<tendons>.*?</tendons>", f"<tendons>{lista}</tendons>", p, count=1, flags=re.S)
        p, b = re.subn(r"<phases\s*/>|<phases>.*?</phases>", fase, p, count=1, flags=re.S)
        if a != 1 or b != 1:
            raise ValueError(f"{nome}: o VPR.DAT não tem a estrutura esperada")
        partes[i] = p
        feitas.add(nome)
    if feitas != set(cabos):
        raise ValueError(f"vigas fora do VPR.DAT: {sorted(set(cabos) - feitas)}")
    return "".join(partes)


SERIES = {"p0": "p03", "pinf": "p00", "mp0": "mp03", "mpinf": "mp00", "ELS-D": "slsD", "ELS-F": "slsF", "ELS-W": "slsW"}
AREAS = {"as_inf": "bottomReinforcementBending", "as_sup": "topReinforcementBending",
         "ato_inf": "bottomReinforcementAct", "ato_sup": "topReinforcementAct", "asw": "transverseReinforcementNec"}


def _tabela(no) -> list[list[float]]:
    return [] if no is None else [[float(d.text) for d in a.findall("double")] for a in no.findall("ArrayOfDouble")]


def ler_resultados(texto: str) -> dict[str, dict]:
    """viga → {"cabos": [(nome, n)], série: [[x m, valores…]]} como o V-PRO gravou (kN, kN·m, kN/m², m²; Asw em m²/m)."""
    saida = {}
    for e in ET.fromstring(texto).iter("m_element"):
        prot, pas = e.find("dataVPR/prestressing"), e.find("dataVPR/passiveReinforcement")
        if prot is None:
            continue
        r = {"cabos": [(t.findtext("name"), int(t.findtext("strandsNumber"))) for t in prot.findall("tendons/Tendon")]}
        r.update({k: _tabela(prot.find(v)) for k, v in SERIES.items()})
        if pas is not None:
            r.update({k: _tabela(pas.find(v)) for k, v in AREAS.items()})
            for k, v in (("flexao_pos", "bendingResultMsdMax"), ("flexao_neg", "bendingResultMsdMin")):
                r[k] = [{f.tag: float(f.text) for f in b if f.text} for b in pas.findall(f"{v}/BendingResult")]
            r["cortante"] = [{f.tag: float(f.text) for f in b if f.text}
                             for b in pas.findall("shearTorsionResult/ShearTorsionResult")]
        saida[e.findtext("m_title")] = r
    return saida


# --- programa ---------------------------------------------------------------------------------------------------------

def _filhos(pid: int, nome: str) -> list[int]:
    cmd = f"(Get-CimInstance Win32_Process -Filter \"ParentProcessId={pid} and Name='{nome}'\").ProcessId"
    r = subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, text=True)
    return [int(x) for x in r.stdout.split()]


def _acionar(pid: int, botao: str) -> None:
    """Aciona um botão da janela pelo UI Automation (sem mouse nem foco)."""
    cmd = ("Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes;$A=[System.Windows.Automation.AutomationElement];"
           f"$c=New-Object System.Windows.Automation.PropertyCondition($A::ProcessIdProperty,{pid});"
           f"$n=New-Object System.Windows.Automation.PropertyCondition($A::NameProperty,'{botao}');"
           "foreach($t in $A::RootElement.FindAll('Children',$c)){$e=$t.FindFirst('Descendants',$n);if($e){"
           "$e.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke();'ok';break}}")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, text=True)
    if "ok" not in r.stdout:
        raise RuntimeError(f"botão {botao} não achado no V-PRO: {r.stderr[-300:]}")


def abrir_e_salvar(pasta: Path) -> Path:
    """Abre o V-PRO do pavimento, salva (recalculado) e fecha; devolve o VPR.DAT."""
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 7                                         # minimizado, sem roubar o foco
    antes = time.time() - 1
    proc = subprocess.Popen([VPRODIM], cwd=pasta, startupinfo=si)
    fim, filho = time.time() + 120, None
    while time.time() < fim:
        for h in ep.janelas(proc.pid):
            if ep.classe(h) == "#32770":                       # ex.: «Necessário alterar o modelo estrutural para VI»
                textos = [c[3] for c in ep.Dialogo(h).controles()]
                ep.Dialogo(h).clicar("OK")
                raise RuntimeError(f"o V-PRO não abriu: {textos}")
        filhos = _filhos(proc.pid, "VPROTQS.EXE")
        if filhos and any("VPRO" in ep.ler_texto(h, 200) for h in ep.janelas(filhos[0])):
            filho = filhos[0]
            break
        time.sleep(1)
    if filho is None:
        raise RuntimeError("o V-PRO não abriu")
    time.sleep(3)
    _acionar(filho, BOTAO_SALVAR)
    dats = []
    while time.time() < fim and not dats:
        time.sleep(1)
        dats = [a for a in pasta.glob("*_VPR.DAT") if a.stat().st_mtime > antes]
    time.sleep(2)
    for h in ep.janelas(filho):
        ep._user32().PostMessageW(h, ep.WM_CLOSE, 0, 0)
    try:
        proc.wait(20)
    except subprocess.TimeoutExpired:
        print("o V-PRO ficou aberto, processo", filho)
    if not dats:
        raise RuntimeError("o V-PRO não gravou o VPR.DAT")
    return dats[0]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Lança cabos no V-PRO do TQS e lê os resultados")
    ap.add_argument("pasta", type=Path, help="pasta VIGAS do pavimento")
    ap.add_argument("cabos", type=Path, help="cabos.json")
    ap.add_argument("--saida", type=Path, help="resultados em JSON")
    args = ap.parse_args(argv)
    if not ep.edificio_permitido(args.pasta):
        raise SystemExit(rf"só edifícios de teste C:\TQS\EST-…: {args.pasta}")
    cabos = json.loads(args.cabos.read_text(encoding="utf-8"))
    dat = abrir_e_salvar(args.pasta)
    texto = dat.read_text(encoding="utf-8-sig")
    dat.write_text(inserir_cabos(texto, cabos), encoding="utf-8")
    dat = abrir_e_salvar(args.pasta)
    res = ler_resultados(dat.read_text(encoding="utf-8-sig"))
    for nome, r in res.items():
        meio = r["pinf"][len(r["pinf"]) // 2] if r["pinf"] else None
        print(f"{nome}: cabos {r['cabos']}, P∞ no meio (x m, kN) {meio}")
    if args.saida:
        args.saida.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
