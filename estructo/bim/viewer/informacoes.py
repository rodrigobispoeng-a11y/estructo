"""Informações do viewer para o cliente e a obra (pedidos do Eng. Rodrigo, 04/12/2026: «nome e descrição dos
elementos», «volume de concreto e fôrmas dos elementos selecionados», «informações do projeto», «organize de forma
amigável e intuitiva para o usuário final»).

Só identificação, geometria e quantitativos que já saem do modelo (lição 14: nenhum resultado de engenharia novo):
- concreto e fôrma por elemento e pavimento: os mesmos números da planta de fôrmas
  (`desenho.quantitativos_planta.quantitativos_por_elemento`, uma ocorrência do pavimento, regras D-747);
- totais do edifício: `consumo.consumo_do_edificio` (todas as repetições; aço só dos detalhes gerados);
- clientes só pelo nome (o CPF/CNPJ do cadastro da obra não vai para um arquivo publicado no site).
Sem Qt.
"""
from __future__ import annotations

import math


def _n(v: float, casas: int = 2) -> str:
    """Número no formato brasileiro: 1.234,56."""
    return f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _cm(v_m: float) -> str:
    """Medida em cm sem casas desnecessárias (0,2 m → «20»; 0,125 → «12,5»)."""
    cm = round(float(v_m) * 100.0, 1)
    return _n(cm, 0) if abs(cm - round(cm)) < 1e-9 else _n(cm, 1)


MASSA_ACO = 7850.0            # kg/m³ (NBR 8800:2008, 4.5.2.9)


def objetos_do_edificio(edificio) -> dict:
    """id → objeto do modelo (pilares do edifício e as listas de cada planta: vigas, lajes, sapatas, blocos…)."""
    saida: dict = {}
    for dono in [edificio, *getattr(edificio, "pavimentos", ())]:
        for valor in vars(dono).values():
            if isinstance(valor, list):
                for x in valor:
                    i = getattr(x, "id", None)
                    if isinstance(i, str) and hasattr(x, "nome"):
                        saida.setdefault(i, x)
    return saida


def _lance(pilar, pavimento_id: str):
    for lance in getattr(pilar, "lances", ()) or ():
        if lance.pavimento_id == pavimento_id:
            return lance
    lances = getattr(pilar, "lances", ()) or ()
    return lances[0] if lances else None


def _dimensoes(caixa) -> str:
    x0, y0, z0, x1, y1, z1 = caixa
    a, b = sorted((x1 - x0, y1 - y0), reverse=True)
    return f"{_n(a)} × {_n(b)} m, altura {_n(z1 - z0)} m"


def _perfil(obj, tipo: str, pavimento_id: str) -> str:
    """O perfil de aço do elemento, ou vazio no concreto."""
    if tipo == "Pilar":
        obj = _lance(obj, pavimento_id)
    return str(getattr(obj, "perfil", "") or "") if tipo in ("Pilar", "Viga", "Barra metálica") else ""


def _vaos_extremos(barra) -> str:
    """MET.9k: o perfil do primeiro e do último vão da terça com transpasse, quando é outro."""
    from estructo.modelo.barras_metalicas import pecas_da_linha
    nome = pecas_da_linha(barra)[0][2]
    return nome if nome != barra.perfil else ""


def descricao(obj, tipo: str, pavimento_id: str, caixa) -> str:
    """Frase curta do elemento, como o engenheiro diria ao cliente («Pilar retangular 20 × 40 cm»)."""
    if tipo == "Estaca":
        x0, y0, z0, x1, y1, z1 = caixa
        return f"Estaca Ø {_cm(min(x1 - x0, y1 - y0))} cm, comprimento {_n(z1 - z0)} m"
    if obj is None:
        return f"{tipo}: {_dimensoes(caixa)}"
    if tipo == "Chapa metálica":                           # MET.25
        return f"Chapa de aço {obj.descricao} mm, {obj.aco}"
    if tipo == "Furos":                                    # AS.7d
        n = len(obj.lugares)
        return f"{n} furo{'s' if n > 1 else ''} de {obj.furo:g} mm".replace(".", ",")
    if tipo == "Parafusos":
        n = len(obj.lugares)
        return f"{n} parafuso{'s' if n > 1 else ''} ø{obj.diametro}, {obj.classe}"
    perfil = _perfil(obj, tipo, pavimento_id)
    if perfil:                                             # MET.20
        nome = getattr(obj, "funcao", "Barra") if tipo == "Barra metálica" else tipo
        extremo = _vaos_extremos(obj) if tipo == "Barra metálica" else ""
        return f"{nome} em perfil {perfil}" + (f", vãos extremos em {extremo}" if extremo else "")
    if tipo == "Pilar":
        lance = _lance(obj, pavimento_id)
        forma = str(getattr(obj, "forma", "") or "Retangular")
        if lance is None:
            texto = f"Pilar {forma.lower()}"
        elif forma == "Circular":
            texto = f"Pilar circular Ø {_cm(lance.b)} cm"
        elif forma == "Retangular" and not getattr(lance, "poligono", None):
            texto = f"Pilar retangular {_cm(lance.b)} × {_cm(lance.h)} cm"
        else:
            texto = f"Pilar {forma.lower()} {_cm(lance.b)} × {_cm(lance.h)} cm"
        return texto + (", inclinado" if getattr(obj, "inclinado", False) else "")
    if tipo in ("Viga", "VigaAlavanca"):
        nome = "Viga alavanca" if tipo == "VigaAlavanca" else "Viga"
        return f"{nome} {_cm(obj.b)} × {_cm(obj.h)} cm"
    if tipo == "Laje":
        return f"Laje {str(getattr(obj, 'tipo', 'maciça')).lower()}, espessura {_cm(obj.espessura)} cm"
    if tipo == "Sapata":
        x0, y0, _z0, x1, y1, _z1 = caixa
        a, b = sorted((x1 - x0, y1 - y0), reverse=True)
        return (f"Sapata {str(getattr(obj, 'tipo', 'isolada')).lower()} {_n(a)} × {_n(b)} m, "
                f"altura {_cm(obj.altura)} cm")
    if tipo == "Tubulão":
        base = f", base Ø {_cm(obj.base)} cm" if obj.base > obj.fuste else ""
        return f"Tubulão Ø {_cm(obj.fuste)} cm{base}, comprimento {_n(obj.comprimento)} m"
    if tipo == "Bloco":
        n = len(getattr(obj, "estacas", ()) or ())
        x0, y0, _z0, x1, y1, _z1 = caixa
        a, b = sorted((x1 - x0, y1 - y0), reverse=True)
        sobre = f" sobre {n} estaca{'s' if n != 1 else ''}" if n else ""
        return f"Bloco{sobre}, {_n(a)} × {_n(b)} m, altura {_cm(obj.altura)} cm"
    if tipo == "Escada":
        from estructo.modelo.escadas_giro import rotulo
        return (f"Escada {rotulo(str(getattr(obj, 'tipo', '')))}, largura {_n(obj.largura)} m, "
                f"espelho {_cm(obj.espelho)} cm, piso {_cm(obj.piso)} cm").replace("  ", " ")
    if tipo == "Consolo":
        return f"Consolo, altura na face {_cm(caixa[5] - caixa[2])} cm"
    if tipo == "Fechamento":
        return str(getattr(obj, "tipo", "") or "Telhas e painéis")
    if tipo == "Muro":
        return f"Muro de arrimo, altura {_n(obj.altura)} m, base {_n(obj.largura_base)} m"
    return f"{tipo}: {_dimensoes(caixa)}"


def _fck(edificio, obj, tipo: str, pavimento) -> float:
    from estructo.modelo.pre_moldado import fck_final_da_peca
    proprio = fck_final_da_peca(edificio, obj, tipo) or getattr(obj, "fck", None) if obj is not None else None
    if proprio:
        return float(proprio)
    if tipo in ("Sapata", "Bloco", "Estaca", "Tubulão", "VigaAlavanca", "Muro"):
        return float(getattr(edificio, "fck_fundacoes", 0.0) or 0.0)
    try:
        return float(edificio.fck_do_pavimento(pavimento, pilares=tipo == "Pilar"))
    except Exception:          # prisma fora de planta: o do edifício
        return float(getattr(edificio, "fck_pilares" if tipo == "Pilar" else "fck", 0.0) or 0.0)


ROTULOS_TIPO = {"VigaAlavanca": "Viga alavanca", "Fechamento": "Telhas e painéis"}


def elementos(edificio, pecas_por_chave: dict) -> dict:
    """chave «elemento|pavimento» → ficha do elemento (grupos de linhas rótulo/valor) para o painel do viewer.
    `pecas_por_chave`: chave → prismas exibidos desse elemento nesse pavimento (todas as ocorrências)."""
    from estructo.desenho import quantitativos_planta as qp
    from estructo.modelo.elementos import LAJE_PI
    try:
        quant = {(q.pavimento_id, q.elemento_id): q for q in qp.quantitativos_por_elemento(edificio)}
    except Exception:          # modelo incompleto: a ficha sai sem a fôrma
        quant = {}
    objetos = objetos_do_edificio(edificio)
    pavs = {p.id: p for p in getattr(edificio, "pavimentos", ())}
    saida = {}
    for chave, prismas in pecas_por_chave.items():
        eid, _, pav_id = chave.partition("|")
        p0 = next((p for p in prismas if p.tipo not in ("Capa", "Enchimento do cálice")), prismas[0])     # PRE.4c: a peça, não a capa dela
        primeira = min(p.ocorrencia for p in prismas)
        uma = [p for p in prismas if p.ocorrencia == primeira]
        xs = [c for p in uma for c in (p.caixa[0], p.caixa[3])]
        ys = [c for p in uma for c in (p.caixa[1], p.caixa[4])]
        caixa = (min(xs), min(ys), min(p.z0 for p in uma), max(xs), max(ys), max(p.z1 for p in uma))
        obj = objetos.get(eid)
        tipo = p0.tipo
        pav = pavs.get(pav_id)
        repeticoes = int(getattr(pav, "repeticoes", 1) or 1) if pav is not None else 1
        q = quant.get((pav_id, eid))
        capa = sum(p.volume for p in uma if p.tipo == "Capa")
        paineis = [p.volume for p in uma if p.tipo == "Painel"]                # PRE.8
        enchimento = sum(p.volume for p in uma if p.tipo == "Enchimento do cálice")        # PRE.14b
        concreto = sum(p.volume for p in uma) - capa - sum(paineis) - enchimento
        perfil = _perfil(obj, tipo, pav_id)
        linhas_q = [("Massa de aço", f"{_n(concreto * MASSA_ACO, 1)} kg")] if perfil else \
            [("Volume de concreto", f"{_n(concreto, 3)} m³")]
        if capa > 0.0:
            linhas_q.append(("Capa moldada no local", f"{_n(capa, 3)} m³"))
        if enchimento > 0.0:
            linhas_q.append(("Enchimento do cálice", f"{_n(enchimento, 3)} m³"))
        if paineis:
            linhas_q = [("Capa e faixas moldadas no local", f"{_n(concreto, 3)} m³"),
                        (f"{'Painéis π' if getattr(obj, "tipo", "") == LAJE_PI else 'Painéis alveolares'} ({len(paineis)})", f"{_n(sum(paineis), 3)} m³")]
        if q is not None and q.forma > 1e-9 and not perfil:
            linhas_q.append(("Área de fôrma", f"{_n(q.forma)} m²"))
        if repeticoes > 1 and not perfil and tipo != "Fechamento":
            linhas_q.append((f"Concreto nos {repeticoes} pavimentos", f"{_n(concreto * repeticoes, 3)} m³"))
        if tipo == "Fechamento":                               # AS.9a: telhas e painéis
            linhas_q = [("Chapas", str(len(chapas := [p for p in uma if not p.arremate and not p.pinos]))), ("Área", f"{_n(sum(p.area for p in chapas))} m²"),
                        ("Massa", f"{_n(sum(p.massa for p in chapas), 0)} kg"),
                        *([("Arremates", f"{_n(sum(p.massa for p in uma if p.arremate), 0)} kg")] if any(p.arremate for p in uma) else ()),
                        *([("Pinos", f"{sum(p.pinos for p in uma)} ({_n(sum(p.massa for p in uma if p.pinos), 1)} kg)")] if any(p.pinos for p in uma) else ())]
        fck = 0.0 if tipo == "Fechamento" else _fck(edificio, obj, tipo, pav)
        material = [("Produto", p0.produto)] if tipo == "Fechamento" else [("Perfil de aço", perfil)] if perfil else [("Concreto", f"C{fck:g} (fck {fck:g} MPa)")] if fck > 0 else []
        cobrimento = getattr(obj, "cobrimento", None) if obj is not None and not perfil else None
        if cobrimento:
            material.append(("Cobrimento", f"{_cm(cobrimento)} cm"))
        posicao = [("Pavimento", pav.nome if pav is not None else "—"),
                   ("Cota de baixo", f"{_n(caixa[2])} m"), ("Cota de cima", f"{_n(caixa[5])} m")]
        if repeticoes > 1:
            posicao.append(("Repetições", f"{repeticoes} pavimentos iguais"))
        saida[chave] = {
            "nome": p0.nome if hasattr(p0, "nome") else "",
            "tipo": ROTULOS_TIPO.get(tipo, tipo),
            "descricao": descricao(obj, tipo, pav_id, caixa),
            "grupos": [["Quantidades", linhas_q], ["Material", material], ["Posição", posicao]],
            "repeticoes": repeticoes,
        }
    return saida


def _sem_documento(texto: str) -> str:
    from estructo.modelo.obra import separar
    return separar(texto)[0].strip()


def projeto(edificio, projeto_obj=None) -> list:
    """Cartões da aba «Projeto»: [título, [(rótulo, valor)]], só com o que estiver preenchido."""
    cartoes = []
    obra = getattr(projeto_obj, "obra", None)
    if obra is not None:
        local = ", ".join(x for x in (obra.endereco, " - ".join(y for y in (obra.cidade, obra.uf) if y)) if x)
        clientes = [_sem_documento(c) for c in (obra.clientes or ([obra.cliente] if obra.cliente else []))]
        linhas = [("Obra", obra.nome), ("Cliente" if len(clientes) < 2 else "Clientes", ", ".join(c for c in clientes if c)),
                  ("Endereço", local)]
        cartoes.append(["Obra", [(r, v) for r, v in linhas if v]])
        autores = []
        for a in obra.autores or ():
            nome, _, registro = str(a).partition("|")
            autores.append(("Responsável técnico", f"{nome.strip()} {('· ' + registro.strip()) if registro.strip() else ''}"
                            .strip()))
        if autores:
            cartoes.append(["Responsáveis", autores])
    norma = str(getattr(edificio, "norma", "") or "")
    ed = [("Edifício", getattr(edificio, "nome", "") or "Edifício"), ("Uso", getattr(edificio, "uso", "") or "")]
    pavs = sorted(getattr(edificio, "pavimentos", ()), key=lambda p: p.cota)
    n_pav = sum(int(getattr(p, "repeticoes", 1) or 1) for p in pavs)
    ed.append(("Pavimentos", f"{n_pav} ({len(pavs)} plantas diferentes)" if n_pav != len(pavs) else str(n_pav)))
    if pavs:
        topo = max(p.cota + (int(getattr(p, 'repeticoes', 1) or 1) - 1) * float(getattr(p, 'pe_direito', 0) or 0)
                   for p in pavs)
        ed.append(("Altura da estrutura", f"{_n(topo - pavs[0].cota)} m"))
    fundacao = str(getattr(edificio, "fundacao", "") or "")
    if fundacao and "definid" not in fundacao.lower():
        ed.append(("Fundação", fundacao))
    cartoes.append(["Edifício", [(r, v) for r, v in ed if v]])
    mat = [("Vigas e lajes", f"C{edificio.fck:g}"), ("Pilares", f"C{edificio.fck_pilares:g}"),
           ("Fundações", f"C{edificio.fck_fundacoes:g}"),
           ("Classe de agressividade", f"{edificio.caa} (NBR 6118)"), ("Aço", "CA-50 e CA-60")]
    if norma:
        mat.append(("Norma de projeto", norma))
    cartoes.append(["Materiais", mat])
    try:
        from estructo.consumo import consumo_do_edificio
        c = consumo_do_edificio(edificio)
        tot = [("Volume de concreto", f"{_n(c.concreto, 1)} m³"), ("Área de fôrma", f"{_n(c.forma, 1)} m²")]
        if c.aco > 0:
            tot.append(("Aço (detalhes emitidos)", f"{_n(c.aco, 0)} kg"))
        if c.area > 0:
            tot.append(("Área construída (estrutura)", f"{_n(c.area, 1)} m²"))
            tot.append(("Espessura média de concreto", f"{_n(100 * c.concreto / c.area, 1)} cm"))
        cartoes.append(["Quantidades da estrutura", tot])
    except Exception:          # modelo incompleto: o cartão de quantidades fica de fora
        pass
    andares = [(p.nome or "—", f"cota {_n(p.cota)} m" + (f", {p.repeticoes}×" if (p.repeticoes or 1) > 1 else ""))
               for p in reversed(pavs)]
    cartoes.append(["Pavimentos", andares])
    return cartoes


def resumo_barras(barras) -> dict:
    """chave «elemento|pavimento» → [(posição, bitola mm, quantidade, comprimento total m)], para a ficha."""
    por: dict = {}
    for b in barras:
        chave = f"{b.elemento_id}|{b.pavimento_id}"
        comp = sum(math.dist(a, c) for a, c in zip(b.pontos, b.pontos[1:]))
        k = (b.posicao, float(b.bitola))
        d = por.setdefault(chave, {})
        q, total = d.get(k, (0, 0.0))
        d[k] = (q + 1, total + comp)
    return {ch: [(pos, bit, q, round(t, 2)) for (pos, bit), (q, t) in sorted(d.items(), key=lambda kv: _ordem(kv[0][0]))]
            for ch, d in por.items()}


def resumo_cabos(cordoalhas) -> dict:
    """LP.8 no viewer: chave «laje|pavimento» → [(feixe, «n cabos × m cordoalhas Ø, comprimento»)] das cordoalhas
    (`lajes.cabos_3d.Cordoalha3D`) de todas as ocorrências, para o grupo «Protensão» da ficha da laje. Comprimento =
    soma dos eixos das cordoalhas (sem a ponta para o macaco)."""
    por: dict = {}
    for c in cordoalhas:
        d = por.setdefault(f"{c.laje_id}|{c.pavimento_id}", {}).setdefault(c.feixe, {"cabos": set(), "n": 0, "L": 0.0,
                                                                                    "bit": set()})
        d["cabos"].add((c.cabo_id, c.ocorrencia))
        d["n"] += 1
        d["L"] += sum(math.dist(a, b) for a, b in zip(c.pontos, c.pontos[1:]))
        d["bit"].add(float(c.bitola))
    saida = {}
    for ch, feixes in por.items():
        linhas = []
        for f, d in sorted(feixes.items(), key=lambda kv: _ordem(kv[0])):
            ncab = len(d["cabos"])
            bit = "/".join(_n(b, 1) for b in sorted(d["bit"]))
            linhas.append((f, f"{ncab} cabo{'s' if ncab != 1 else ''}, {d['n']} cordoalha{'s' if d['n'] != 1 else ''}"
                              f" Ø {bit} mm, {_n(d['L'], 1)} m"))
        saida[ch] = linhas
    return saida


def _ordem(pos: str):
    import re
    return tuple(int(t) if t.isdigit() else t for t in re.split(r"(\d+)", str(pos)))
