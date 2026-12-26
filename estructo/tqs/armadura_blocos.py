"""T.5N3b: as posições do «Ferro Inteligente» do desenho do bloco do TQS viram a armação do bloco do Estructo. Sem Qt.

O TQS desenha cada bloco em ``<edifício>\\FUNDAC\\<projeto>B<nnn>.DWG`` (lido por `dwg_ferros`, formato em
docs/inventario/TQS-DWG-FERROS.md), com ``nnn`` o número do bloco em ``NOMBLOF.DAT`` (versão, quantidade e pares
número / nome). A armação importada fica no bloco (`BlocoEstacas.armadura_tqs`, forma serializável) e, no
detalhamento, vira uma `ArmacaoBloco` com os números de posição do TQS no lugar da armação calculada.

Bloco de 2 estacas (B1 do Mod-Padrão, conferido com a listagem BLOCO.LST), nas famílias do arranjo da prancha 007 do
escritório (`armacao.armar_duas_estacas`, D-429):
- estribo do TQS com a seção do bloco (N1 4 ø6,3 135/60 c/12,5) → anel da pele, (L − 2c) × (B − 2c);
- reto com as dobras para cima (N2 5 ø12,5 reto 129, dobras 32) → tirante sobre as estacas («faixa x»);
- reto com as dobras para baixo (N3 3 ø6,3 reto 129, dobras 7) → armadura superior («superior x»);
- o outro estribo (N4 7 ø6,3 57/45 c/20) → estribos verticais, (b − 2c) × (h − 2c).
O comprimento dos fechados é o do Estructo (ganchos de 135° da NBR 6118, como nas vigas e pilares importados, D-524).

Blocos de 3 e 4 estacas (T.5N3b2, D-528), pela armação do Estructo do mesmo bloco (`base`), que dá o arranjo (linhas
das estacas, níveis dos tirantes), com as posições do TQS no lugar das peças dela (conferido com a BLOCO.LST: «Laterl»,
«Prin.X/Y», «Susp.X/Y»):
- contorno não retangular (B4 do Mod-Padrão, 3 estacas): retos de comprimento variável → malha x e malha y (a direção
  pela faixa de distribuição na planta do TQS, perpendicular às barras); retos fixos → tirantes sobre os lados das
  estacas («4x3 N2»: 4 barras em cada um dos 3 lados); poligonal → cinta em anel fechado no polígono do TQS, C =
  perímetro + 40ø (o traspasse da pele, D-249; hipótese da D-528);
- retangular de 4 ou mais estacas em grade (B5): o N de menor número → pele («Laterl», U horizontais em pares); dos
  outros, em cada direção o de faixa mais estreita (quantidade × espaçamento) → tirante sobre cada linha de estacas,
  o outro → gaiola (∩ e U).
Bloco de 1 estaca (T.10e3, os 48 blocos da OBRA-2, conferidos com a tabela de ferros do TQS da prancha 003), no arranjo da
prancha 005 do escritório (`uma_estaca`, D-250): três estribos fechados no desenho do TQS:
- o de seção igual à planta do bloco (B3: N1 3 ø8 70/70 c/20) → estribo horizontal, lado = lado do bloco − 2c;
- os outros dois, verticais (N2 3 ø10 67,4/48 e N3 3 ø10 67,4/50): o de faixa de distribuição em y na planta do TQS
  fica no plano xz («estribo vertical x»), o de faixa em x no plano yz («vertical y»); medidas b − 2c × h − 2c.
Os comprimentos são os do Estructo (ganchos de `uma_estaca.ganchos_n1`, D-250/D-436; D-524): B3 N2 2·(61 + 42) + 23 =
229 e N3 2·(61 + 44) + 23 = 233, os da tabela do TQS.
Os outros arranjos ficam com a armação do Estructo, com aviso.
"""

from __future__ import annotations

import math
from dataclasses import replace
from pathlib import Path

from estructo.tqs.dwg_ferros import DesenhoTQS, ler_dwg_tqs

ORIGEM = "TQS"


def mapa_de_blocos(pasta_fundac: str | Path) -> dict[str, Path]:
    """Nome do bloco → DWG, pelo NOMBLOF.DAT (versão, quantidade e pares número / nome) e os desenhos
    ``<projeto>B<nnn>.DWG``."""
    return mapa_por_nomes(pasta_fundac, "NOMBLOF.DAT", "B")


def nomes_por_numero(pasta_fundac: str | Path, arquivo_nomes: str = "NOMBLOF.DAT") -> dict[int, str]:
    """Número do elemento na FUNDAC → nome, pelo arquivo de nomes do TQS (``NOMBLOF.DAT``: versão, quantidade e pares
    número / nome)."""
    nomes = Path(pasta_fundac) / arquivo_nomes
    if not nomes.exists():
        return {}
    linhas = [ln.strip() for ln in nomes.read_text(encoding="cp1252", errors="replace").splitlines() if ln.strip()]
    pares = linhas[2:]
    return {int(n): nome for n, nome in zip(pares[0::2], pares[1::2]) if n.isdigit()}


def mapa_por_nomes(pasta_fundac: str | Path, arquivo_nomes: str, letra: str) -> dict[str, Path]:
    """Nome do elemento → DWG, pelo arquivo de nomes do TQS (``NOMBLOF.DAT`` dos blocos, ``NOMSAPF.DAT`` das sapatas:
    versão, quantidade e pares número / nome) e os desenhos ``<projeto><letra><nnn>.DWG`` da pasta FUNDAC."""
    pasta = Path(pasta_fundac)
    nomes = pasta / arquivo_nomes
    if not nomes.exists():
        return {}
    linhas = [ln.strip() for ln in nomes.read_text(encoding="cp1252", errors="replace").splitlines() if ln.strip()]
    desenhos = {p.stem.upper(): p for p in pasta.iterdir() if p.suffix.upper() == ".DWG" and len(p.stem) == 8}
    projetos = {s[:4] for s in desenhos if s[4] == letra}
    if len(projetos) != 1 or len(linhas) < 2:
        return {}
    projeto = projetos.pop()
    saida: dict[str, Path] = {}
    pares = linhas[2:]
    for num, nome in zip(pares[0::2], pares[1::2]):
        if num.isdigit():
            arq = desenhos.get(f"{projeto}{letra}{int(num):03d}")
            if arq is not None:
                saida[nome] = arq
    return saida


def dados_do_bloco(desenho: DesenhoTQS, arquivo: str = "") -> dict:
    """Forma serializável das posições do desenho do bloco, para `BlocoEstacas.armadura_tqs`."""
    ferros = []
    for f in desenho.ferros:
        ferros.append({
            "n": f.posicao, "tipo": f.tipo, "codigo": f.codigo_tipo, "qtd": f.quantidade, "mult": f.multiplicador,
            "phi": f.bitola, "reto": f.comprimento_reto, "dobra_ini": f.dobra_inicio, "dobra_fim": f.dobra_fim,
            "superior": f.dobras_para_baixo, "b": f.estribo_b, "h": f.estribo_h, "cobrimento": f.cobrimento,
            "esp": f.espacamento, "variaveis": list(f.comprimentos), "poligono": [list(p) for p in f.poligono],
            "faixas": [[a.x1, a.y1, a.x2, a.y2] for a in f.faixas]})
    return {"origem": ORIGEM, "arquivo": arquivo, "ferros": ferros, "avisos": list(desenho.avisos)}


def ler_bloco(caminho: str | Path) -> dict:
    caminho = Path(caminho)
    return dados_do_bloco(ler_dwg_tqs(caminho), caminho.name)


def _qtd(f) -> int:
    return int(f["qtd"]) * max(1, int(f["mult"]))


def _esp(f):                                    # c/12,5 do N1 do B1 fica 12,5
    if not f.get("esp"):
        return None
    return int(f["esp"]) if abs(f["esp"] - round(f["esp"])) < 1e-6 else round(float(f["esp"]), 2)


def _direcao(f, reserva: str) -> str:
    """Direção das barras do ferro distribuído: perpendicular à faixa de distribuição da planta do TQS (a primeira);
    sem faixa, `reserva`."""
    if not f.get("faixas"):
        return reserva
    x1, y1, x2, y2 = f["faixas"][0]
    return "x" if abs(x2 - x1) < abs(y2 - y1) else "y"


def _u(f) -> tuple[int, int, int]:
    return round(f["dobra_ini"]), round(f["reto"]), round(f["dobra_fim"])


def armacao_importada(contrato, dados: dict, aco: str = "50A", base=None):
    """`ArmacaoBloco` com as posições do TQS (números do TQS) no bloco `contrato` (`fundacoes.blocos.contrato.Bloco`).
    `base`: a armação do Estructo do mesmo bloco (blocos de 3 e mais estacas). Levanta `ForaDoDominio` quando o arranjo
    do bloco ainda não tem a correspondência (o detalhe fica o do Estructo)."""
    from estructo.aplicacoes.sapata import gancho_estribo_cm
    from estructo.fundacoes.blocos import armacao as ar
    from estructo.fundacoes.blocos.reacoes import ForaDoDominio
    if len(contrato.estacas) == 1:
        return _uma_estaca(contrato, dados)
    if len(contrato.estacas) != 2 or not ar.em_linha_x(contrato):
        familias = {p.familia for p in base.pecas} if base is not None else set()
        if "tirante lado" in familias and "cinta" in familias:
            return _poligonal(contrato, dados, base)
        if len(contrato.estacas) >= 4 and familias & {"gaiola x", "faixa x"} and "malha x" not in familias:
            return _maior(contrato, dados)
        raise ForaDoDominio(f"armadura do TQS de bloco de {len(contrato.estacas)} estacas nesse arranjo ainda não "
                            "importada; fica a do Estructo (D-528)")
    x0, x1, _y0, _y1 = ar._retangulo(contrato)
    lx = 100 * (x1 - x0)
    ferros = dados.get("ferros", [])
    estribos = [f for f in ferros if f["codigo"] == 2 and f.get("b") and f.get("h")]
    retos = [f for f in ferros if f["codigo"] == 0]
    if len(estribos) != 2 or not retos:
        raise ForaDoDominio("desenho do bloco do TQS com peças fora do arranjo de 2 estacas (anel, tirante, superior "
                            "e estribos); fica a armação do Estructo (D-527)")
    anel = min(estribos, key=lambda f: abs(max(f["b"], f["h"]) - lx))
    vertical = next(f for f in estribos if f is not anel)
    avisos = [f"armadura importada do TQS ({dados.get('arquivo') or 'DWG'})"]
    avisos += [f"TQS: {a}" for a in dados.get("avisos", [])]

    qtd, esp = _qtd, _esp

    def fechado(f):
        c = f.get("cobrimento") or 100 * contrato.cobrimento
        a, b = round(f["b"] - 2 * c), round(f["h"] - 2 * c)
        g = gancho_estribo_cm(float(f["phi"]), aco)
        if g is None:
            raise ForaDoDominio(f"N{f['n']}: sem pino de dobramento para o estribo ø{f['phi']:g} (Tabela 9.2)")
        return (a, b), ar._meio_para_cima(2 * (a + b) + 2 * g)

    pecas = []
    medidas, c_anel = fechado(anel)
    pecas.append(ar.Peca("anel pele", float(anel["phi"]), qtd(anel), esp(anel), medidas, marca=int(anel["n"]),
                         comprimento=c_anel))
    for f in retos:
        trechos = (round(f["dobra_ini"]), round(f["reto"]), round(f["dobra_fim"]))
        if f["superior"]:
            pecas.append(ar.Peca("superior x", float(f["phi"]), qtd(f), esp(f), trechos, marca=int(f["n"])))
        else:
            pecas.append(ar.Peca("faixa x", float(f["phi"]), qtd(f), None, trechos, marca=int(f["n"]),
                                 posicao=contrato.estacas[0].y))
    medidas, c_vert = fechado(vertical)
    pecas.append(ar.Peca("estribo transversal", float(vertical["phi"]), qtd(vertical), esp(vertical), medidas,
                         marca=int(vertical["n"]), comprimento=c_vert))
    ordem = {"anel pele": 0, "faixa x": 1, "superior x": 2, "estribo transversal": 3}
    pecas.sort(key=lambda p: (ordem[p.familia], p.marca))
    outros = [f for f in ferros if f not in estribos and f not in retos]
    avisos += [f"N{f['n']}: ferro do tipo {f['codigo']} do TQS no bloco ainda não importado (D-527)" for f in outros]
    return ar.ArmacaoBloco(contrato.id, tuple(pecas), tuple(avisos), False), avisos


def _avisos(dados: dict) -> list[str]:
    return [f"armadura importada do TQS ({dados.get('arquivo') or 'DWG'})"] + [f"TQS: {a}" for a in
                                                                              dados.get("avisos", [])]


def _poligonal(contrato, dados: dict, base):
    """Bloco de contorno não retangular (D-481) com as posições do TQS (cabeçalho do módulo, D-528)."""
    from estructo.fundacoes.blocos import armacao as ar
    from estructo.fundacoes.blocos.reacoes import ForaDoDominio
    ferros = sorted(dados.get("ferros", []), key=lambda f: f["n"])
    malhas = [f for f in ferros if f["codigo"] == 0 and f.get("variaveis")]
    retos = [f for f in ferros if f["codigo"] == 0 and not f.get("variaveis")]
    cintas = [f for f in ferros if f["codigo"] == 4 and len(f.get("poligono") or []) >= 3]
    lados = [p for p in base.pecas if p.familia == "tirante lado"]
    if len(malhas) != 2 or not cintas or sum(max(1, int(f["mult"])) for f in retos) != len(lados):
        raise ForaDoDominio("desenho do bloco do TQS com peças fora do arranjo do bloco poligonal (malhas x e y, "
                            "tirantes nos lados e cinta); fica a armação do Estructo (D-528)")
    pecas = []
    dirs = [_direcao(f, d) for f, d in zip(malhas, ("x", "y"))]
    if sorted(dirs) != ["x", "y"]:
        dirs = ["x", "y"]
    for f, d in zip(malhas, dirs):
        var = tuple(round(v) for v in f["variaveis"])
        pecas.append(ar.Peca(f"malha {d}", float(f["phi"]), len(var), _esp(f),
                             (round(f["dobra_ini"]), max(var), round(f["dobra_fim"])), grupos=max(1, int(f["mult"])),
                             marca=int(f["n"]), variaveis=var))
    fila = [f for f in retos for _ in range(max(1, int(f["mult"])))]
    for p, f in zip(lados, fila):
        pecas.append(replace(p, bitola=float(f["phi"]), quantidade=int(f["qtd"]), trechos=_u(f), marca=int(f["n"]),
                             comprimento=None))
    for f in cintas:
        pts = [tuple(q) for q in f["poligono"]]
        segs = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:] + pts[:1])]
        phi = float(f["phi"])
        comp = ar._meio_para_cima(sum(segs) + 40 * phi / 10.0)        # anel fechado: perímetro + ℓ0 = 40ø (D-528)
        # D-528 (Eng. Rodrigo, 06/12/2026, «C da tabela do TQS»): com a tabela de ferros do TQS, o C da cinta é o dela
        # (OBRA-1 B11/B18 ø5: 537; 522,2 + 40ø daria 542); o perímetro + 40ø fica para o bloco sem tabela
        linha = next((t for t in dados.get("tabela") or () if len(t) >= 5 and int(t[1]) == int(f["n"])), None)
        if linha is not None and int(linha[4]) > 0:
            comp = int(linha[4])
        pecas.append(ar.Peca("cinta", phi, _qtd(f), _esp(f), tuple(ar._mais_proximo(v) for v in segs),
                             marca=int(f["n"]), comprimento=comp))
    pecas.sort(key=lambda p: p.marca)
    usados = malhas + retos + cintas
    avisos = _avisos(dados) + [f"N{f['n']}: ferro do tipo {f['codigo']} do TQS no bloco ainda não importado (D-528)"
                               for f in ferros if f not in usados]
    return ar.ArmacaoBloco(contrato.id, tuple(pecas), tuple(avisos), False), avisos


def _maior(contrato, dados: dict):
    """Bloco retangular de 4 ou mais estacas em grade (D-433, B10 da prancha 006) com as posições do TQS (cabeçalho do
    módulo, D-528)."""
    from estructo.fundacoes.blocos import armacao as ar
    from estructo.fundacoes.blocos.reacoes import ForaDoDominio
    ferros = sorted(dados.get("ferros", []), key=lambda f: f["n"])
    retos = [f for f in ferros if f["codigo"] == 0 and not f.get("variaveis")]
    if len(retos) != 5:
        raise ForaDoDominio("desenho do bloco do TQS com peças fora do arranjo do bloco de 4 estacas (pele, tirantes e "
                            "gaiolas nas duas direções); fica a armação do Estructo (D-528)")
    pele, resto = retos[0], retos[1:]
    por_dir: dict[str, list] = {"x": [], "y": []}
    for f, reserva in zip(resto, ("x", "x", "y", "y")):
        por_dir[_direcao(f, reserva)].append(f)
    if any(len(v) != 2 for v in por_dir.values()):
        raise ForaDoDominio("desenho do bloco do TQS sem as duas peças (tirante e gaiola) em cada direção; fica a "
                            "armação do Estructo (D-528)")
    pecas = [ar.Peca("pele", float(pele["phi"]), int(pele["qtd"]), _esp(pele), _u(pele),
                     grupos=max(1, int(pele["mult"])), marca=int(pele["n"]))]
    for d in ("x", "y"):
        tirante, gaiola = sorted(por_dir[d], key=lambda f: int(f["qtd"]) * float(f.get("esp") or 0.0))
        linhas = sorted({round(e.y if d == "x" else e.x, 6) for e in contrato.estacas})
        if max(1, int(tirante["mult"])) != len(linhas):
            raise ForaDoDominio(f"N{tirante['n']}: {tirante['mult']} faixas do TQS e {len(linhas)} linhas de estacas "
                                f"em {d}; fica a armação do Estructo (D-528)")
        for v in linhas:
            pecas.append(ar.Peca(f"faixa {d}", float(tirante["phi"]), int(tirante["qtd"]), None, _u(tirante),
                                 marca=int(tirante["n"]), posicao=v))
        pecas.append(ar.Peca(f"gaiola {d}", float(gaiola["phi"]), int(gaiola["qtd"]), _esp(gaiola), _u(gaiola),
                             grupos=max(1, int(gaiola["mult"])), marca=int(gaiola["n"])))
    avisos = _avisos(dados) + [f"N{f['n']}: ferro do tipo {f['codigo']} do TQS no bloco ainda não importado (D-528)"
                               for f in ferros if f not in retos]
    return ar.ArmacaoBloco(contrato.id, tuple(pecas), tuple(avisos), False), avisos


def _uma_estaca(contrato, dados: dict):
    """Bloco sobre uma estaca com as posições do TQS (cabeçalho do módulo, T.10e3)."""
    from estructo.fundacoes.blocos import armacao as ar
    from estructo.fundacoes.blocos.reacoes import ForaDoDominio
    from estructo.fundacoes.blocos.uma_estaca import ganchos_n1
    ferros = sorted(dados.get("ferros", []), key=lambda f: f["n"])
    estribos = [f for f in ferros if f["codigo"] == 2 and f.get("b") and f.get("h")]
    if len(estribos) != 3:
        raise ForaDoDominio("desenho do bloco do TQS sobre uma estaca sem os três estribos (horizontal e dois "
                            "verticais); fica a armação do Estructo (D-250)")
    x0, x1, y0, y1 = ar._retangulo(contrato)
    lx, ly = 100 * (x1 - x0), 100 * (y1 - y0)
    anel = min(estribos, key=lambda f: abs(f["b"] - lx) + abs(f["h"] - ly))
    verticais = [f for f in estribos if f is not anel]

    def em_y(f) -> bool | None:
        """Faixa de distribuição na planta do TQS ao longo de y (o estribo fica no plano xz)."""
        fx = [abs(b[2] - b[0]) for b in f.get("faixas") or [] if len(b) >= 4]
        fy = [abs(b[3] - b[1]) for b in f.get("faixas") or [] if len(b) >= 4]
        if not fx or abs(sum(fy) - sum(fx)) < 1e-6:
            return None
        return sum(fy) > sum(fx)

    dirs = [em_y(f) for f in verticais]
    if dirs[0] is None or dirs[0] == dirs[1]:
        verticais.sort(key=lambda f: f["h"])           # sem faixa que decida: o mais baixo no plano xz (N2 = N3 − 2)
    elif not dirs[0]:
        verticais.reverse()
    c_bloco = 100 * contrato.cobrimento

    def lados(f):
        c = f.get("cobrimento") or c_bloco
        return ar._mais_proximo(f["b"] - 2 * c), ar._mais_proximo(f["h"] - 2 * c)

    a, b = lados(anel)
    phi = float(anel["phi"])
    pecas = [ar.Peca("estribo horizontal", phi, _qtd(anel), _esp(anel), (a, b, a, b, ganchos_n1(phi)),
                     marca=int(anel["n"]))]
    for familia, f in zip(("estribo vertical x", "estribo vertical y"), verticais):
        bv, hv = lados(f)
        phi = float(f["phi"])
        pecas.append(ar.Peca(familia, phi, _qtd(f), _esp(f), (bv, hv, bv, hv, ganchos_n1(phi)), marca=int(f["n"])))
    pecas.sort(key=lambda p: p.marca)
    avisos = _avisos(dados) + [f"N{f['n']}: ferro do tipo {f['codigo']} do TQS no bloco ainda não importado (D-250)"
                               for f in ferros if f not in estribos]
    return ar.ArmacaoBloco(contrato.id, tuple(pecas), tuple(avisos), False), avisos

