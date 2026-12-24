"""Do furo ao trecho: camadas propostas, correlações como sugestão e gravação no projeto (item 8.57).

Fluxo: `propor` monta as linhas da conferência a partir do furo; o usuário edita; `aplicar` grava solos,
perfil e NA do trecho e guarda em `segment['sondagem']` o furo e a proposta original. `marcas` compara o
projeto atual com a proposta: valor igual ao proposto na mesma camada é "correlação: <fonte>"; o resto é
"informado". Assim uma edição posterior na tabela de solos deixa de ser marcada como correlação, sem
estado a mais para manter.

Argilas (D-190): Su = 10·N é resistência NÃO drenada, de curto prazo. Numa contenção permanente, usada como
c com φ = 0, ela reduz muito o empuxo ativo. Por isso a hipótese conservadora: φ' e c' ficam vazios, para
informar, com o Su ao lado como referência; `su_argilas=True` é a escolha explícita do usuário, marcada como
não drenada.

Profundidades: `topo_em` é a profundidade, no furo, do topo do terreno contido (boca do furo = 0). Negativa:
o topo está acima da boca, e esse trecho sai como camada sem dados, a informar."""
from __future__ import annotations

import copy
import math

from estructo.fundacoes.sapatas.sapatacalc import correlacoes as CR
from .sondagem import validar_sondagem

CAMPOS = ("gamma", "gamma_sat", "phi", "c", "E")
INFORMADO = "informado"
FONTE_GAMMA = "Godoy (1972)"
FONTE_PHI = "Teixeira (1996)"
FONTE_C_AREIA = "c' = 0 em solo granular"
FONTE_SU = "Su = 10·N, Teixeira & Godoy (1996), não drenado"
FONTE_E = "E = α·K·N, Teixeira & Godoy (1996)"
TOL_Z = 1e-3


def _g(v: float) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def camadas_iniciais(furo: dict) -> list[dict]:
    """Camadas do furo; sem nenhuma, uma só até o fim do NSPT, sem tipo (para o usuário dividir)."""
    if furo["layers"]:
        return copy.deepcopy(furo["layers"])
    fim = max((z + 1. for z, _ in furo["nspt"]), default=1.)
    return [dict(top=0., bottom=fim, description="", type=None)]


def juntar(camadas: list[dict], i: int) -> list[dict]:
    """Junta a camada i com a de baixo. Com tipos diferentes o tipo fica vazio, para o usuário escolher: nada
    é decidido em silêncio."""
    if not 0 <= i < len(camadas) - 1:
        raise ValueError("Escolha uma camada que tenha outra abaixo.")
    a, b = camadas[i], camadas[i + 1]
    desc = " / ".join(d for d in (a["description"], b["description"]) if d)[:1000]
    nova = dict(top=a["top"], bottom=b["bottom"], description=desc, type=a["type"] if a["type"] == b["type"] else None)
    return camadas[:i] + [nova] + camadas[i + 2:]


def dividir(camadas: list[dict], z: float) -> list[dict]:
    """Divide a camada que contém a profundidade z; as duas partes herdam tipo e descrição."""
    for i, c in enumerate(camadas):
        if c["top"] + TOL_Z < z < c["bottom"] - TOL_Z:
            return camadas[:i] + [dict(c, bottom=float(z)), dict(c, top=float(z))] + camadas[i + 1:]
    raise ValueError(f"A profundidade {_g(z)} m não fica dentro de uma camada.")


FONTE_SEM_DADOS = "Trecho sem dados de sondagem, acima da primeira camada ou da boca do furo: informe os parâmetros."


def _vazia(de, ate, descricao, tipo, n, avisos) -> dict:
    return dict(de=de, ate=ate, tipo=tipo, descricao=descricao, n=n, su=None, avisos=avisos, fontes={}, **{k: None for k in CAMPOS})


def _linha(tipo, descricao, de, ate, n, avisos, su_argilas) -> dict:
    p = CR.propriedades(tipo, n)
    lin = _vazia(de, ate, descricao, tipo, n, avisos + p.avisos)
    if p.gamma is not None:
        lin.update(gamma=p.gamma, gamma_sat=p.gamma_sat)
        lin["fontes"].update(gamma=FONTE_GAMMA, gamma_sat=FONTE_GAMMA)
    if p.E is not None:
        lin["E"] = round(p.E, 2)
        lin["fontes"]["E"] = FONTE_E
    if p.phi is None:
        return lin
    if p.drenado:
        lin.update(phi=round(p.phi, 1), c=0.)
        lin["fontes"].update(phi=FONTE_PHI, c=FONTE_C_AREIA)
        return lin
    lin["su"] = p.c
    if su_argilas:
        lin.update(phi=0., c=p.c)
        lin["fontes"].update(phi=FONTE_SU, c=FONTE_SU)
        lin["avisos"].append(f"{tipo}: φ = 0 e c = Su, análise não drenada, de curto prazo. Em contenção permanente, confira com c' e φ' drenados (D-190).")
    else:
        lin["avisos"].append(f"{tipo}: informe φ' e c' drenados. Su = {_g(p.c)} kPa fica só como referência, porque é de curto prazo (D-190).")
    return lin


def propor(furo: dict, camadas: list[dict], topo_em: float = 0., fim: float | None = None, su_argilas: bool = False,
           muro: bool = False) -> tuple[list[dict], list[str]]:
    """Linhas da conferência, em profundidade a partir do topo do terreno contido. `fim`: onde o perfil
    termina (h solo no muro); None na cortina, em que a última camada vai até o pé. Avisos gerais à parte."""
    validar_sondagem(dict(furo, layers=camadas))
    if not camadas:
        raise ValueError("A sondagem não tem camadas.")
    linhas, avisos = [], []
    lacuna = camadas[0]["top"] - topo_em
    if lacuna > TOL_Z:
        linhas.append(_vazia(0., round(min(lacuna, fim) if fim is not None else lacuna, 3), "Sem dados de sondagem", None, None, [FONTE_SEM_DADOS]))
    for c in camadas:
        a, b = max(c["top"], topo_em), c["bottom"]
        if fim is not None:
            b = min(b, topo_em + fim)
        if b - a <= TOL_Z:
            continue
        n, av = CR.n_medio(furo["nspt"], a, b)
        linhas.append(_linha(c["type"], c["description"], round(a - topo_em, 3), round(b - topo_em, 3), n, list(av), su_argilas))
    if not linhas:
        raise ValueError("O furo termina acima do topo do terreno contido: confira a profundidade do topo no furo.")
    fundo = camadas[-1]["bottom"] - topo_em
    if fim is not None and fundo < fim - TOL_Z:
        linhas[-1]["ate"] = round(fim, 3)
        avisos.append(f"O furo termina a {_g(fundo)} m do topo, antes de h solo ({_g(fim)} m): a última camada foi estendida até h solo.")
    if fim is None and muro:
        avisos.append(f"O furo alcança {_g(fundo)} m a partir do topo do aterro: o perfil inteiro entra; a camada na cota da base é o solo de fundação (item 8.66).")
    elif fim is None:
        avisos.append(f"O furo alcança {_g(fundo)} m a partir do topo do terreno contido; a última camada vale até o pé da estaca. Com o pé abaixo disso, confira.")
    return linhas, avisos


def na_proposto(furo: dict) -> tuple[float | None, str]:
    """Profundidade do NA no furo. Sem NA e sem furo declarado seco: na superfície, como no SapataCalc e na
    hipótese D-11 (conservadora), com aviso."""
    if furo["water_depth"] is not None:
        return float(furo["water_depth"]), ""
    if furo["dry"]:
        return None, ""
    return 0., "NA não identificado no laudo e furo não declarado seco: adotado na superfície, a favor da segurança. Informe o medido ou marque furo seco."


def _exigir(linhas: list[dict]) -> None:
    faltam = [f"{_g(k['de'])} a {_g(k['ate'])} m" for k in linhas if any(k.get(c) is None for c in ("gamma", "phi", "c"))]
    if faltam:      # c' vazio não vira 0: o usuário não o informou (D-190)
        raise ValueError("Informe γ, φ' e c' das camadas de " + "; ".join(faltam) + ".")


def _nome_solo(k: dict, usados: dict) -> str:
    base = k["tipo"] or "Solo"
    if k.get("n") is not None:
        base = f"{base} (N {_g(round(k['n'], 1))})"
    params = tuple(k.get(c) for c in CAMPOS)
    nome, i = base, 2
    while nome in usados and usados[nome] != params:
        nome, i = f"{base} {i}", i + 1
    usados[nome] = params
    return nome


def _aplicar_cortina(seg: dict, linhas: list[dict], z_na: float | None, topo_em: float) -> None:
    from .project import cota_topo_cortina
    c, solos, perfil, usados = seg["cortina"], [], [], {}
    for j, k in enumerate(linhas):
        nome = _nome_solo(k, usados)
        if not any(s["name"] == nome for s in solos):
            s = dict(name=nome, gamma=k["gamma"], gamma_sat=k.get("gamma_sat"), phi=k["phi"], c=k.get("c") or 0.)
            if k.get("E") is not None:
                s["E"] = k["E"]      # mola por Schmitt (1995), `deslocamento.kh_schmitt`
            solos.append(s)
        perfil.append(dict(ate=None if j == len(linhas) - 1 else k["ate"], solo=nome))
    c["solos"], c["perfil"] = solos, perfil
    topo = cota_topo_cortina(seg)
    c["na_contido"] = None if z_na is None else topo - max(z_na - topo_em, 0.)
    if z_na is None:
        c["na_escavado"] = None


def _aplicar_muro(seg: dict, linhas: list[dict], z_na: float | None, topo_em: float) -> None:
    so = seg["soil"]
    prim = linhas[0]
    so.update(gamma=prim["gamma"], phi=prim["phi"], c=prim.get("c") or 0.)
    so["gamma_sat"] = next((k["gamma_sat"] for k in linhas if k.get("gamma_sat") is not None), None)
    # item 8.66: o perfil inteiro, sem cortar na base; as camadas do aterro (até h solo) e o solo de fundação (a camada na
    # cota da base) saem dele na validação (`project._derivar_do_perfil`)
    so["perfil"] = [
        dict(name=k["tipo"] or "Solo", thickness=round(k["ate"] - k["de"], 9), gamma=k["gamma"], gamma_sat=k.get("gamma_sat"), phi=k["phi"], c=k.get("c") or 0.)
        for k in linhas]
    so["layers"] = []
    if z_na is None:
        so["water_level"] = None
    else:
        na = so["h_soil"] - max(z_na - topo_em, 0.)
        so["water_level"] = na if na > 0. else None


def etapas_com_na(seg: dict) -> list[int]:
    """Etapas (1, 2, ...) da cortina com NA próprio, que prevalece sobre o NA de partida (`project.fases_trecho`)."""
    fases = (seg.get("cortina") or {}).get("fases") or ()
    return [i for i, f in enumerate(fases, start=1) if isinstance(f, dict) and (f.get("na_contido") is not None or f.get("na_escavado") is not None)]


def aplicar(seg: dict, linhas: list[dict], proposta: list[dict], furo: dict, z_na: float | None, topo_em: float = 0., arquivo: str = "",
            avisos: tuple | list = (), na_adotado: bool = False) -> None:
    """Grava no trecho, no lugar, as linhas conferidas. A validação de murocalc.project decide o resto. O NA vai para o NA de partida; o das etapas que têm NA próprio não muda, porque é entrada do usuário e `descricao_furo` o declara."""
    _exigir(linhas)
    if seg.get("typology") == "CORTINA":
        _aplicar_cortina(seg, linhas, z_na, topo_em)
    else:
        _aplicar_muro(seg, linhas, z_na, topo_em)
    seg["sondagem"] = dict(furo=copy.deepcopy(furo), topo_em=float(topo_em), arquivo=str(arquivo)[:200], z_na=z_na, avisos=[str(a)[:500] for a in avisos][:20], na_adotado=bool(na_adotado),
                           linhas=[{a: k.get(a) for a in ("de", "ate", "tipo", "n", "su", "fontes", *CAMPOS)} for k in proposta])


def validar_bloco(b, w: str = "") -> None:
    """Falha fechada do bloco `segment['sondagem']`."""
    if not isinstance(b, dict) or {"furo", "topo_em", "arquivo", "z_na", "linhas"} - set(b):
        raise ValueError(f"{w}sondagem: faltam dados do bloco.")
    validar_sondagem(b["furo"])
    for nome in ("topo_em", "z_na"):
        v = b[nome]
        if v is None and nome == "z_na":
            continue
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
            raise ValueError(f"{w}sondagem: {nome} deve ser um número finito.")
    if not isinstance(b["arquivo"], str) or not isinstance(b["linhas"], list) or len(b["linhas"]) > 51:
        raise ValueError(f"{w}sondagem: arquivo em texto e até 51 linhas.")
    for k in b["linhas"]:
        if not isinstance(k, dict) or not isinstance(k.get("fontes"), dict):
            raise ValueError(f"{w}sondagem: linha inválida.")
        for c in ("de", "ate"):
            if isinstance(k.get(c), bool) or not isinstance(k.get(c), (int, float)):
                raise ValueError(f"{w}sondagem: {c} deve ser um número finito.")
        for c in ("de", "ate", "n", "su", *CAMPOS):
            v = k.get(c)
            if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)):
                raise ValueError(f"{w}sondagem: {c} deve ser um número finito.")


def _perfil_atual(seg: dict) -> list[dict]:
    """Camadas de agora, com de, até e valores: as mesmas chaves das linhas. Até None na última da cortina."""
    if seg.get("typology") == "CORTINA":
        from .project import solos_perfil
        solos, perfil = solos_perfil(seg)
        por_nome, z, saida = {s["name"]: s for s in solos}, 0., []
        for k in perfil:
            s = por_nome[k["solo"]]
            saida.append(dict(de=z, ate=k["ate"], nome=k["solo"], **{c: s.get(c) for c in CAMPOS}))
            z = k["ate"] if k["ate"] is not None else z
        return saida
    so = seg["soil"]
    if not so.get("layers"):
        return [dict(de=0., ate=so["h_soil"], nome="", gamma=so["gamma"], gamma_sat=so.get("gamma_sat"), phi=so["phi"], c=so.get("c"), E=None)]
    saida, z = [], 0.
    for k in so["layers"]:
        saida.append(dict(de=z, ate=z + k["thickness"], nome=k.get("name") or "", **{c: k.get(c) for c in CAMPOS}))
        z += k["thickness"]
    return saida


def marcas(seg: dict) -> list[dict]:
    """Camadas atuais com a origem de cada valor: {de, ate, nome, tipo, n, su, valores: {campo: valor}, origem: {campo: texto}}.
    Sem bloco de sondagem, lista vazia."""
    b = seg.get("sondagem")
    if not b:
        return []
    atual, saida = _perfil_atual(seg), []
    for i, k in enumerate(atual):
        ultima = i == len(atual) - 1
        prop = next((p for p in b["linhas"] if abs(p["de"] - k["de"]) < TOL_Z
                     and ((k["ate"] is None and ultima) or (k["ate"] is not None and abs(p["ate"] - k["ate"]) < TOL_Z))), None)
        origem = {}
        for c in CAMPOS:
            v, f = k.get(c), (prop or {}).get("fontes", {}).get(c)
            if v is None:
                origem[c] = "—"
            elif prop is not None and f and prop.get(c) is not None and abs(float(prop[c]) - float(v)) < 1e-6:
                origem[c] = f"hipótese: {f}" if f == FONTE_C_AREIA else f"correlação: {f}"
            else:
                origem[c] = INFORMADO
        saida.append(dict(de=k["de"], ate=k["ate"], nome=k["nome"], tipo=(prop or {}).get("tipo"), n=(prop or {}).get("n"), su=(prop or {}).get("su"),
                          valores={c: k.get(c) for c in CAMPOS}, origem=origem))
    return saida


ROTULOS_CURTOS = {"gamma": "γ", "gamma_sat": "γsat", "phi": "φ'", "c": "c'", "E": "E"}
_REFERENCIAS = {FONTE_GAMMA: "godoy_1972", FONTE_PHI: "teixeira_1996", FONTE_SU: "teixeira_godoy_su", FONTE_E: "teixeira_godoy_e"}


def origem_da_camada(k: dict) -> str:
    """Origem dos valores de uma camada de `marcas`, agrupada: "correlação: Godoy (1972): γ, γsat; informado: φ', c'"."""
    grupos: dict[str, list] = {}
    for c in CAMPOS:
        if k["origem"][c] != "—":
            grupos.setdefault(k["origem"][c], []).append(ROTULOS_CURTOS[c])
    return "; ".join(f"{o}: {', '.join(v)}" for o, v in grupos.items())


def referencias(seg: dict) -> list[str]:
    """Texto das fontes das correlações em uso no perfil atual, sem repetição."""
    usadas = []
    for k in marcas(seg):
        for o in k["origem"].values():
            chave = _REFERENCIAS.get(o.removeprefix("correlação: "))
            if chave and CR.FONTES[chave] not in usadas:
                usadas.append(CR.FONTES[chave])
    return usadas


def descricao_furo(b: dict, seg: dict | None = None) -> str:
    """Uma frase com a origem do perfil, para a tela e a memória. Com `seg`, diz quais etapas não usam o NA importado."""
    f = b["furo"]
    partes = [f"Furo {f['name']}"]
    if b["arquivo"]:
        partes.append(f"arquivo {b['arquivo']}")
    t = b["topo_em"]
    partes.append("topo do terreno contido na boca do furo" if abs(t) < TOL_Z else
                  (f"topo do terreno contido a {_g(t)} m abaixo da boca do furo" if t > 0 else f"topo do terreno contido a {_g(-t)} m acima da boca do furo"))
    z = b["z_na"]
    if b.get("na_adotado"):
        partes.append("NA não informado no laudo, adotado na superfície, a favor da segurança")
    else:
        partes.append("importado como furo seco" if z is None else f"NA importado a {_g(z)} m no furo")
    texto = "; ".join(partes) + "."
    etapas = etapas_com_na(seg) if seg else []
    if etapas:
        texto += f" As etapas {', '.join(map(str, etapas))} têm NA próprio, que prevalece sobre o importado."
    return texto
