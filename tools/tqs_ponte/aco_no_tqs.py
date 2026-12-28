"""MET.21d (D-3079): vigas e pilares em perfil de aço pela ponte com o TQS V26. Só a biblioteca padrão; vai junto do montar_no_tqs.py.

Rodadas EST-MET-01 a EST-MET-05 (TQS V26.8.42, pacote tqs-3.0.23, 25/12/2026):
- O modelo aceita o nome do perfil e do material (`BASME_GEOPIL_SECAONP_DEF`/`MATERNP_DEF` e os da viga). Os setters do pacote gravam lixo,
  por isso a chamada direta da DLL. O pilar pede o tipo «outras não padrão» e o contorno do perfil já girado.
- O edifício novo não tem o cadastro dos perfis e dos aços, a API não o cria, e o FXEXTME para no lote normal, mas deixa o LDF. Com as
  tabelas TSECOES e TMATERIAIS no LDF, o FXFORMAS o aceita, e a grelha e o pórtico usam a área e as inércias da tabela.
- Pilar em U (EST-MET-15 a 20, D-3361): o TQS centra o contorno no centro de gravidade, que no U cai fora do aço, e recusa as vigas que chegam
  ali. O pilar vai com a alma no ponto do Estructo; e o nome do perfil não aceita aspas.
- No LDF a viga vem com a seção «0.0/0.0». Sem trocar pela caixa do perfil o lote termina sem erro e perde a carga de parte das vigas.
"""
from __future__ import annotations

import math
import re
import subprocess
import time
from pathlib import Path

TIPOS = {"I": 1, "U": 2}               # tipo da seção no TSECOES (o do U medido em EST-MET-18 e 19, D-3361)
E_ACO, G_ACO, POISSON, DILATACAO, PESO_ACO = 2.0e7, 7.7e6, 0.3, 1.2e-5, 7.85         # tf/m² e tf/m³, os do catálogo de materiais do TQS
MATERIAIS = {"ASTM A36": "ASTM A36 250MPa", "ASTM A572 Gr. 50": "ASTM A572 50 345MPa"}          # os nomes do catálogo do TQS
CASCATA = re.compile("Comando nao reconhecido|Projeto não gravado|Cálculo de cargas não efetuado|Excedido limite de erros|INDTRE|NNOVIG")
ESPERA = 600                           # s por programa do TQS
SEM_CADASTRO = ("edifício em aço: a ponte põe os perfis e os aços nos dados de cada planta ao processar. Se você reprocessar pelo "
                "gerenciador do TQS, a extração de formas para, porque o edifício não tem o cadastro dos perfis (D-3079)")


def nome_do_perfil(perfil: dict) -> str:
    return perfil["nome"].replace("×", "x").replace('"', "pol")          # o LDF não lê aspas dentro do nome


def nome_do_aco(perfil: dict) -> str:
    return MATERIAIS.get(perfil["aco"], f"{perfil['aco']} {perfil['fy']:g}MPa")


def _alma_ao_cg(perfil: dict) -> float:
    """Do eixo da alma do U ao centro de gravidade das três chapas (cm)."""
    b, tw = perfil["b"], perfil["tw"]
    mesas = 2 * (b - tw) * perfil["tf"]
    return mesas * b / 2 / (mesas + perfil["h"] * tw)


def insercao(perfil: dict | None, angulo: float, centro) -> tuple[float, float]:
    """O ponto de inserção do pilar no TQS: no U, o centro de gravidade com a alma no ponto do pilar do Estructo."""
    if not perfil or perfil.get("forma") != "U":
        return tuple(centro)
    d, a = _alma_ao_cg(perfil), math.radians(angulo)
    return round(centro[0] + d * math.cos(a), 6) + 0.0, round(centro[1] + d * math.sin(a), 6) + 0.0


def contorno(perfil: dict, angulo: float) -> list[tuple[float, float]]:
    """Os vértices do I (12) ou do U (8, alma à esquerda) em cm, do centro de gravidade e já girados: o TQS não gira o contorno pelo
    ângulo da seção."""
    x, y, a, tf = perfil["b"] / 2, perfil["h"] / 2, perfil["tw"] / 2, perfil["tf"]
    if perfil.get("forma") == "U":
        x0 = -_alma_ao_cg(perfil) - a
        x, i = x0 + perfil["b"], x0 + perfil["tw"]
        pts = [(x0, -y), (x, -y), (x, -y + tf), (i, -y + tf), (i, y - tf), (x, y - tf), (x, y), (x0, y)]
    else:
        pts = [(-x, -y), (x, -y), (x, -y + tf), (a, -y + tf), (a, y - tf), (x, y - tf), (x, y), (-x, y), (-x, y - tf), (-a, y - tf),
               (-a, -y + tf), (-x, -y + tf)]
    c, s = math.cos(math.radians(angulo)), math.sin(math.radians(angulo))
    return [(round(u * c - v * s, 6), round(u * s + v * c, 6)) for u, v in pts]


def perfis_do_pacote(dados: dict) -> list[dict]:
    """Um perfil por nome, na ordem em que aparecem."""
    todos = [v.get("perfil") for p in dados["plantas"] for v in p["vigas"]]
    todos += [lc.get("perfil") for p in dados["pilares"] for lc in p["lances"]]
    return list({p["nome"]: p for p in todos if p}.values())


def tabelas(perfis: list[dict]) -> str:
    """TSECOES (J, I forte, I fraca em m⁴, A em m²; tipo; tw, h, bf, tf, bf2, tf2 em cm; peso em tf/m) e TMATERIAIS."""
    linhas = ["TSECOES"]
    for p in perfis:
        linhas.append(f"   '{nome_do_perfil(p)}' {p['j'] / 1e8:.14f} {p['ix'] / 1e8:.14f} {p['iy'] / 1e8:.14f} {p['area'] / 1e4:.14f} "
                      f"{TIPOS[p.get('forma', 'I')]} {p['tw']:.3f} {p['h']:.3f} {p['b']:.3f} {p['tf']:.3f} {p['b']:.3f} {p['tf']:.3f} {p['massa'] / 1000:.5f} 0")
    linhas += ["FIM", "TMATERIAIS"]
    for nome, fy in {nome_do_aco(p): p["fy"] for p in perfis}.items():
        linhas.append(f"   '{nome}' {PESO_ACO:.9f} {E_ACO:.9f} {G_ACO:.9f} {POISSON:.9f} {DILATACAO:.12f} {fy * 100:.9f}")
    return "\n".join([*linhas, "FIM"]) + "\n"


def completar_ldf(texto: str, perfis: list[dict]) -> str:
    """O LDF com as tabelas e a caixa do perfil em cada trecho de viga. ValueError se sobrar viga sem seção ou perfil sem tabela."""
    texto = texto.replace("\r\n", "\n")
    caixas = {nome_do_perfil(p): f"{p['b']:g}/{p['h']:g}" for p in perfis}
    if fora := sorted(set(re.findall(r"(?<!\S)SEC\s+(?:-\n\s*)?'([^']*)'", texto)) - caixas.keys()):
        raise ValueError(f"perfil fora do pacote de ida: {', '.join(fora)}")
    # o SEC pode vir depois do DFS e do EXC, em qualquer trecho e na linha de continuação (« -» no fim)
    trechos = list(re.finditer(r"(?<!\S)(S\d+[ \t]+)([\d.]+)/([\d.]+)(?!\S)", texto))
    partes, fim, zeradas = [], 0, []
    for m, seguinte in zip(trechos, [*trechos[1:], None]):
        resto = texto[m.end():seguinte.start() if seguinte else None]
        resto = resto[:q.start() if (q := re.search(r"(?<! -)\n", resto)) else None]
        sec = re.search(r"(?<!\S)SEC\s+(?:-\n\s*)?'([^']*)'", resto)
        if sec:
            partes += [texto[fim:m.start()], m[1], caixas[sec[1]]]
            fim = m.end()
        elif not float(m[2]) or not float(m[3]):
            zeradas.append(re.findall(r"(?m)^[ \t]*([^\s\d]\S*)[ \t]+S\d+[ \t]", texto[:m.end()])[-1])
    if zeradas:
        raise ValueError(f"viga sem seção no LDF: {', '.join(dict.fromkeys(zeradas))}")
    texto = "".join([*partes, texto[fim:]])
    if re.search(r"(?m)^\s*TSECOES\s*$", texto):
        return texto
    novo, n = re.subn(r"(?m)^(PROJETO\s+\d+[ \t]*\n)", lambda m: m[1] + tabelas(perfis), texto, count=1)
    if not n:
        raise ValueError("LDF sem a linha PROJETO")
    return novo


def gravar_texto(funcao, ponteiro, valor: str, charset: str) -> None:
    import ctypes
    funcao(ctypes.byref(ctypes.c_void_p(ponteiro)), ctypes.c_char_p(valor.encode(charset)))


def no_pilar(geo, perfil: dict | None, charset: str) -> None:
    """Nome do perfil e do aço na geometria do pilar; sem perfil, apaga os que ficaram do elemento anterior."""
    dll = geo.m_model.m_eagme
    gravar_texto(dll.BASME_GEOPIL_SECAONP_DEF, geo.m_geopil, nome_do_perfil(perfil) if perfil else "", charset)
    gravar_texto(dll.BASME_GEOPIL_MATERNP_DEF, geo.m_geopil, nome_do_aco(perfil) if perfil else "", charset)


def na_viga(geo, perfil: dict | None, charset: str) -> None:
    dll = geo.m_model.m_eagme
    gravar_texto(dll.BASME_GEOVIG_SECAONP_DEF, geo.m_geovig, nome_do_perfil(perfil) if perfil else "", charset)
    gravar_texto(dll.BASME_GEOVIG_MATERNP_DEF, geo.m_geovig, nome_do_aco(perfil) if perfil else "", charset)


def pasta_dos_programas(*referencias) -> Path:
    """A EXEC\\X64 do TQS a partir do Python ou do pacote dele; sem achar, a da instalação padrão."""
    for ref in referencias:
        for pasta in Path(ref).resolve().parents:
            for x in (pasta / "X64", pasta / "EXEC" / "X64"):
                if (x / "FXFORMAS.EXE").is_file():
                    return x
    return Path(r"C:\TQSW\EXEC\X64")


def _rodar(programa: Path, pasta: Path, entrada=subprocess.DEVNULL, saida=subprocess.DEVNULL) -> int:
    # minimizado e sem foco (regra das rodadas em segundo plano)
    info = None
    if hasattr(subprocess, "STARTUPINFO"):
        info = subprocess.STARTUPINFO()
        info.dwFlags, info.wShowWindow = subprocess.STARTF_USESHOWWINDOW, 7
    return subprocess.run([str(programa)], cwd=pasta, stdin=entrada, stdout=saida, startupinfo=info, timeout=ESPERA, check=False).returncode


def formas(pasta_tqs, plantas: list[str], completar, programas: Path, rodar=_rodar, depois_da_extracao=None) -> str | None:
    """As fôrmas planta a planta, no lugar da etapa de plantas do lote, com o LDF completado por `completar(planta, texto)` (as tabelas do aço, a
    escada), se vier. `depois_da_extracao()`, se vier, corre com todas as plantas extraídas e nenhuma processada. Vai até a última planta e
    devolve os erros de todas, com o que o TQS diz de cada uma, ou None."""
    falhas: dict[str, str] = {}

    def passo(funcao, planta: str) -> None:
        if planta not in falhas:
            try:
                erro = funcao(Path(pasta_tqs) / planta, completar, programas, rodar)
            except (OSError, ValueError, subprocess.TimeoutExpired) as falha:
                erro = str(falha)
            if erro:
                falhas[planta] = f"{planta}: {erro}"
    if depois_da_extracao is None:
        for planta in plantas:
            passo(_extrair, planta)
            passo(_processar_formas, planta)
        return "\n".join(falhas.values()) or None
    for planta in plantas:
        passo(_extrair, planta)
    if not falhas:
        try:
            erro = _sem_perder_os_ldf(pasta_tqs, plantas, depois_da_extracao)
        except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as falha:
            erro = str(falha)
        if erro:
            return erro
    for planta in plantas:
        passo(_processar_formas, planta)
    return "\n".join(falhas.values()) or None


def _sem_perder_os_ldf(pasta_tqs, plantas: list[str], passo) -> str | None:
    """Gravar o edifício pela API apaga o LDF das plantas (EST-OP-ESCADA, V26.8.42, 26/12/2026): os textos voltam depois do passo."""
    textos = {ldf: ldf.read_bytes() for p in plantas if (ldf := Path(pasta_tqs) / p / f"{p}.LDF").is_file()}
    erro = passo()
    for ldf, texto in textos.items():
        ldf.write_bytes(texto)
    return erro


def _extrair(pasta: Path, completar, programas: Path, rodar) -> str | None:
    ldf = pasta / f"{pasta.name}.LDF"
    desde = time.time() - 2.0
    rodar(programas / "FXEXTME.EXE", pasta)          # sai com código de erro mesmo depois de gravar o LDF
    if not ldf.is_file() or ldf.stat().st_mtime < desde:
        return "o TQS não gravou o LDF da planta (FXEXTME)"
    if completar:
        novo = completar(pasta.name, ldf.read_bytes().decode("cp1252").replace("\r\n", "\n"))
        ldf.write_bytes(novo.replace("\n", "\r\n").encode("cp1252"))
    return None


def _processar_formas(pasta: Path, _completar, programas: Path, rodar) -> str | None:
    lst = pasta / f"{pasta.name}.LST"
    with (pasta / f"{pasta.name}.LDF").open("rb") as entrada, lst.open("wb") as saida:
        rodar(programas / "FXFORMAS.EXE", pasta, entrada, saida)
    erros = [" ".join(x.split("ERRO:", 1)[1].split()) for x in lst.read_bytes().decode("cp1252", errors="replace").splitlines() if "ERRO:" in x]
    # os erros em cascata não dizem a causa: só entram quando não há outro
    uteis = [x for x in dict.fromkeys(erros) if not CASCATA.match(x)] or erros[:1]
    return f"o TQS recusou a planta (FXFORMAS): {'; '.join(uteis[:5])}" if erros else None
