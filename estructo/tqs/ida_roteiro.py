"""T.11c (caminho escolhido pelo Eng. Rodrigo em 27/11/2026, D-657: V22 importando o DWG de fôrmas): roteiro de
lançamento no Modelador Estrutural do TQS. Sem Qt.

Na V22 o DWG/DXF de fôrmas entra só como desenho de referência; pilares, vigas e lajes são lançados à mão sobre ele
(docs.tqs.com.br, Modelador Estrutural: «Dados atuais» e «Inserir» nas abas Pilares, Vigas e Lajes, nessa ordem).
O roteiro lista, planta a planta e já nas unidades do TQS (cm, tf, tf/m, tf/m², graus), o que lançar, a partir do
pacote de ida (`estructo.tqs.ida.pacote`). Texto simples em UTF-8, para imprimir ou deixar ao lado da tela.
"""
from __future__ import annotations

from typing import Any


def _n(v: float) -> str:
    """Número com até 2 casas, sem zeros à direita e com vírgula decimal (como as telas do TQS)."""
    texto = f"{float(v):.2f}".rstrip("0").rstrip(".")
    return "0" if texto in ("-0", "") else texto.replace(".", ",")


def _ponto(p) -> str:
    return f"({_n(p[0])}; {_n(p[1])})"


def _secao(lc: dict[str, Any]) -> str:
    if lc["secao"] == "R":
        giro = f", ângulo {_n(lc['angulo'])}°" if abs(lc.get("angulo", 0.0)) > 1e-9 else ""
        return f"retangular {_n(lc['b'])} × {_n(lc['h'])}{giro}"
    if lc["secao"] == "C":
        return f"circular Ø{_n(lc['b'])}"
    return "poligonal: " + " ".join(_ponto(p) for p in lc["poligono"])


def roteiro(pacote: dict[str, Any]) -> str:
    """Roteiro de lançamento, planta por planta, de baixo para cima."""
    ed = pacote["edificio"]
    linhas = [f"ROTEIRO DE LANÇAMENTO NO TQS — {ed['nome']}",
              "Unidades do Modelador: coordenadas e seções em cm, cargas em tf, tf/m e tf/m², ângulos em graus.",
              f"Concreto: vigas e lajes C{_n(ed['fck_vigas_lajes'])}, pilares C{_n(ed['fck_pilares'])}, "
              f"fundações C{_n(ed['fck_fundacoes'])}; CAA {ed['caa']}.",
              "Casos: " + ", ".join(f"{c['nome']} ({c['natureza'].lower()})" for c in pacote["casos"]), "",
              "NA V26 (automático): no Python do TQS, nesta pasta, rode «python montar_no_tqs.py ida.json» (ensaio, "
              "não grava) e depois com --gravar (cria o edifício novo a partir do modelo padrão). Na V22: à mão, "
              "abaixo.", "",
              "PLANTAS (Gerenciador › Edifício › Plantas, de baixo para cima)"]
    for p in pacote["plantas"]:
        rep = f", {p['repeticoes']} repetições" if p["repeticoes"] > 1 else ""
        linhas.append(f"  {p['nome']}: pé-direito {_n(p['pe_direito'])} m{rep}")
    for p in pacote["plantas"]:
        linhas += ["", f"=== {p['nome'].upper()} ==="]
        lances = [(pil, lc) for pil in pacote["pilares"] for lc in pil["lances"] if lc["planta"] == p["nome"]]
        if lances:
            linhas.append("Pilares (seção do lance que chega a esta planta):")
            for pil, lc in lances:
                extra = f"; nasce em {pil['nasce']} ({pil['nasce_em'].lower()}), morre em {pil['morre']}" \
                    if lc is pil["lances"][0] else ""
                linhas.append(f"  {pil['nome']}: centro {_ponto(lc['centro'])}, {_secao(lc)}{extra}")
        if p["vigas"]:
            linhas.append("Vigas (eixo pelo centroide da seção):")
            for v in p["vigas"]:
                dfs = f", DFS {_n(v['dfs'])}" if abs(v["dfs"]) > 1e-9 else ""
                linhas.append(f"  {v['nome']}: {_n(v['b'])} × {_n(v['h'])}{dfs}; "
                              + " → ".join(_ponto(q) for q in v["pontos"]))
                for c in v["cargas"]:
                    trecho = "" if c["trecho"] is None else f" de {_n(c['trecho'][0])} a {_n(c['trecho'][1])} cm"
                    linhas.append(f"      carga linear {c['caso']}: {_n(c['valor'])} tf/m{trecho}")
        if p["lajes"]:
            linhas.append("Lajes (clicar no ponto interno):")
            for laje in p["lajes"]:
                reb = f", rebaixo {_n(laje['rebaixo'])}" if abs(laje["rebaixo"]) > 1e-9 else ""
                cargas = "; ".join(f"{k} {_n(v)} tf/m²" for k, v in laje["cargas"].items()) or "sem carga"
                linhas.append(f"  {laje['nome']}: ponto {_ponto(laje['ponto'])}, h = {_n(laje['espessura'])}"
                              f"{reb}, {laje['tipo'].lower()}; {cargas}")
                for e in laje.get("estacas", ()):
                    molas = "molas pela sondagem" if e["molas"] is None else "molas Z, X e Y " + "; ".join(map(_n, e["molas"])) + " tf/m"
                    linhas.append(f"    estaca {e['nome']} (Lajes, Radier): ponto {_ponto(e['ponto'])}, diâmetro {_n(e['diametro'])}, comprimento "
                                  f"{_n(e['comprimento'])}, {_n(e['embutimento'])} dentro da laje; {molas}")
        if p["cargas"]:
            linhas.append("Cargas da planta:")
            for c in p["cargas"]:
                if c["tipo"] == "concentrada":
                    comp = ", ".join(f"{k.upper()} {_n(c[k])}" for k in ("fx", "fy", "fz", "mx", "my")
                                     if abs(c[k]) > 1e-9)
                    linhas.append(f"  {c['nome']} ({c['caso']}): concentrada em {_ponto(c['ponto'])}: {comp} (tf, tf·m)")
                elif c["tipo"] == "linear":
                    linhas.append(f"  linear {c['caso']} {_n(c['valor'])} tf/m: "
                                  + " → ".join(_ponto(q) for q in c["pontos"]))
                else:
                    linhas.append(f"  por área {c['caso']} {_n(c['valor'])} tf/m² na região "
                                  + " ".join(_ponto(q) for q in c["poligono"]))
    if pacote["avisos"]:
        linhas += ["", "AVISOS (o que não entrou ou entrou simplificado)"] + [f"  - {a}" for a in pacote["avisos"]]
    return "\n".join(linhas) + "\n"


# MONTAR-NO-TQS.bat: dois cliques na pasta da ida fazem o ensaio, perguntam e montam + processam no TQS V26.
# Conferido na V26.8.42 do Eng. Rodrigo (28/11/2026, D-682): a V26 NÃO traz um python.exe próprio; o manual
# «Programação TQS Python» (TQSW\EXEC\Python) pede um Python 64 bits ≥ 3.7 do python.org e o pacote `TQS` pelo pip, a
# partir do .whl dessa pasta. A instalação deixou o instalador em TQSW\EXEC\X64 (python-3.13.3) e o Python em
# %LOCALAPPDATA%\Programs\Python\Python313. Ordem de busca: TQS_PYTHON; Python313/312 do usuário; outro Python3* do
# usuário ou de Program Files; o lançador «py -3». Sem o pacote, o .bat oferece instalar o .whl da V26 (pergunta S/N).
# Texto em ASCII (cmd.exe).
PASTAS_TQSW = (r"C:\TQSW", r"C:\TQSWV26\TQSW")
PYTHONS_PREFERIDOS = (r"%LOCALAPPDATA%\Programs\Python\Python313\python.exe",
                      r"%LOCALAPPDATA%\Programs\Python\Python312\python.exe")


def script_bat() -> str:
    """MONTAR-NO-TQS.bat (CRLF)."""
    L = ["@echo off", "setlocal", 'cd /d "%~dp0"', 'set "PY=%TQS_PYTHON%"', "if defined PY goto :python"]
    L += [f'if not defined PY if exist "{c}" set "PY={c}"' for c in PYTHONS_PREFERIDOS] + ["if defined PY goto :python"]
    for base in (r"%LOCALAPPDATA%\Programs\Python", r"%ProgramFiles%"):
        L.append(f'for /d %%D in ("{base}\\Python3*") do if exist "%%D\\python.exe" set "PY=%%D\\python.exe"')
    L += ["if defined PY goto :python",
          'for /f "delims=" %%P in (\'py -3 -c "import sys;print(sys.executable)" 2^>nul\') do set "PY=%%P"',
          "if defined PY goto :python",
          "echo Nao achei um Python 64 bits. A V26 pede o Python do python.org (o instalador fica em TQSW\\EXEC\\X64).",
          "echo Instale-o ou defina a variavel TQS_PYTHON com o caminho do python.exe.",
          "pause", "exit /b 1",
          ":python",
          "echo Python: %PY%",
          '"%PY%" -c "import TQS" 2>nul',
          "if not errorlevel 1 goto :montar",
          'set "WHL="']
    L += [f'for %%W in ("{t}\\EXEC\\Python\\tqs-*.whl") do set "WHL=%%~fW"' for t in PASTAS_TQSW]
    L += ["if not defined WHL (",
          "  echo O pacote TQS nao esta neste Python e nao achei o tqs-*.whl em TQSW\\EXEC\\Python.",
          "  pause", "  exit /b 1", ")",
          "echo O pacote TQS da V26 nao esta instalado neste Python.",
          'choice /c SN /m "Instalar agora pelo pip o pacote que veio com o TQS (%WHL%)"',
          "if errorlevel 2 exit /b 1",
          '"%PY%" -m pip install --user "%WHL%"',
          "if errorlevel 1 (pause & exit /b 1)",
          ":montar",
          '"%PY%" montar_no_tqs.py ida.json',
          "if errorlevel 1 (pause & exit /b 1)",
          "echo.",
          'choice /c SN /m "Criar o edificio novo no TQS, lancar os elementos e processar"',
          "if errorlevel 2 exit /b 0",
          '"%PY%" montar_no_tqs.py ida.json --tudo',
          "pause"]
    return "\r\n".join(L) + "\r\n"
