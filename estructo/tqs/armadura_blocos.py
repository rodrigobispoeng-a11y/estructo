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
Os blocos de 3 e mais estacas ainda saem com a armação do Estructo, com aviso (D-527).
"""

from __future__ import annotations

from pathlib import Path

from estructo.tqs.dwg_ferros import DesenhoTQS, ler_dwg_tqs

ORIGEM = "TQS"


def mapa_de_blocos(pasta_fundac: str | Path) -> dict[str, Path]:
    """Nome do bloco → DWG, pelo NOMBLOF.DAT (versão, quantidade e pares número / nome) e os desenhos
    ``<projeto>B<nnn>.DWG``."""
    pasta = Path(pasta_fundac)
    nomblof = pasta / "NOMBLOF.DAT"
    if not nomblof.exists():
        return {}
    linhas = [ln.strip() for ln in nomblof.read_text(encoding="cp1252", errors="replace").splitlines() if ln.strip()]
    desenhos = {p.stem.upper(): p for p in pasta.iterdir() if p.suffix.upper() == ".DWG" and len(p.stem) == 8}
    projetos = {s[:4] for s in desenhos if s[4] == "B"}
    if len(projetos) != 1 or len(linhas) < 2:
        return {}
    projeto = projetos.pop()
    saida: dict[str, Path] = {}
    pares = linhas[2:]
    for num, nome in zip(pares[0::2], pares[1::2]):
        if num.isdigit():
            arq = desenhos.get(f"{projeto}B{int(num):03d}")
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
            "esp": f.espacamento, "variaveis": list(f.comprimentos), "poligono": [list(p) for p in f.poligono]})
    return {"origem": ORIGEM, "arquivo": arquivo, "ferros": ferros, "avisos": list(desenho.avisos)}


def ler_bloco(caminho: str | Path) -> dict:
    caminho = Path(caminho)
    return dados_do_bloco(ler_dwg_tqs(caminho), caminho.name)


def armacao_importada(contrato, dados: dict, aco: str = "50A"):
    """`ArmacaoBloco` com as posições do TQS (números do TQS) no bloco `contrato` (`fundacoes.blocos.contrato.Bloco`).
    Levanta `ForaDoDominio` quando o arranjo do bloco ainda não tem a correspondência (o detalhe fica o do Estructo)."""
    from estructo.aplicacoes.sapata import gancho_estribo_cm
    from estructo.fundacoes.blocos import armacao as ar
    from estructo.fundacoes.blocos.reacoes import ForaDoDominio
    if not ar.em_linha_x(contrato) or len(contrato.estacas) != 2:
        raise ForaDoDominio(f"armadura do TQS de bloco de {len(contrato.estacas)} estacas ainda não importada; "
                            "fica a do Estructo (D-527)")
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

    def qtd(f):
        return int(f["qtd"]) * max(1, int(f["mult"]))

    def fechado(f):
        c = f.get("cobrimento") or 100 * contrato.cobrimento
        a, b = round(f["b"] - 2 * c), round(f["h"] - 2 * c)
        g = gancho_estribo_cm(float(f["phi"]), aco)
        if g is None:
            raise ForaDoDominio(f"N{f['n']}: sem pino de dobramento para o estribo ø{f['phi']:g} (Tabela 9.2)")
        return (a, b), ar._meio_para_cima(2 * (a + b) + 2 * g)

    def esp(f):                                 # c/12,5 do N1 do B1 fica 12,5
        if not f.get("esp"):
            return None
        return int(f["esp"]) if abs(f["esp"] - round(f["esp"])) < 1e-6 else round(float(f["esp"]), 2)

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
