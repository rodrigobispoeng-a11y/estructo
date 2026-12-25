"""P.6c7d e K.10 (pedidos do Eng. Rodrigo de 13/11/2026, 11h59 a 12h02 de Cuiabá): nível vinculado a um pavimento. Sem Qt.

Contrato com a frente de Análise (os nomes não mudam):
- `NivelVinculado(pavimento, desnivel)`: `desnivel` em m, positivo para baixo (como o DFS da viga); `pavimento` é o id do
  pavimento; None = o pavimento do próprio elemento;
- `cota(nivel, edificio, pavimento_id, indice=1)`: a cota absoluta (m) do nível visto pelo elemento que está na planta
  `pavimento_id`, na ocorrência `indice` dela (1..repetições; 1 na planta que não se repete). Parâmetros extras além do
  contrato: `pavimento_id` (o pavimento do elemento, que resolve o None) e `indice` (a ocorrência do elemento).

Ocorrência do pavimento-alvo (a cota de cada ocorrência é a de `Edificio.instancias`, cota + (k − 1) × pé-direito):
- alvo = o próprio pavimento do elemento: a mesma ocorrência do elemento;
- alvo que não se repete: a cota única dele;
- alvo que se repete e elemento num pavimento que também se repete: a mesma ocorrência do elemento (ocorrência que o
  alvo não tem é erro: `ValueError`, a validação acusa);
- alvo que se repete e elemento num pavimento que não se repete (o contrato não diz; D-272, hipótese): a ocorrência do
  alvo mais próxima do pavimento do elemento (a primeira se o alvo fica acima, a última se fica abaixo).

O vínculo é vivo: `dfs` e `altura` do muro (`nivel_topo`, `nivel_base`) e `desnivel_inicio` e `desnivel_fim` da escada
(`nivel_inicio`, `nivel_fim`) passam a ser derivados. `sincronizar_niveis(edificio)` os recalcula a partir das cotas e
pés-direitos dos pavimentos e roda: nos comandos de domínio que criam ou alteram o elemento e em `comandos.aplicar`
(também no desfazer e refazer); na troca dos dados do edifício (a janela que muda cotas e pés-direitos,
`SubstituirEdificio`); na abertura do arquivo (`arquivo_provisorio.de_dicionario`, por onde passa também o SQLite).
Na laje em rampa (VI.10e7, D-2917) os dois níveis mandam na lista `rampa`, que se remapeia em proporção entre o pé e o topo.
Nível None: o campo continua dado do usuário, como antes (arquivo antigo sem os campos abre igual).

Pavimento que se repete (H.3): o valor da ocorrência 1 fica no próprio elemento; a ocorrência em que o valor derivado é
outro (o alvo não se repete e o elemento sim) ganha uma exceção H.3 só com o campo derivado, que a sincronização mantém
e tira quando deixa de ser preciso. Os campos `nivel_*` e `apoios` não variam por ocorrência (`pavimento_tipo.FIXOS`).
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass
from typing import Any

TOL_COTA = 1e-6            # m: abaixo disso duas cotas são a mesma (exceção H.3 desnecessária, base no topo)
CASAS = 9                  # arredondamento das cotas derivadas (o mesmo do `Edificio.encadear_cotas`)


@dataclass
class NivelVinculado:
    """Nível de um elemento vinculado a um pavimento: a cota do pavimento (na ocorrência, `cota`) menos `desnivel` (m,
    positivo para baixo). `pavimento` None = o pavimento do próprio elemento."""
    pavimento: str | None = None
    desnivel: float = 0.0
    auxiliar: int | None = None    # K.10h: número do nível auxiliar (`NivelAuxiliar`) do pavimento-alvo; None = a planta


# campo do nível → campo derivado, por tipo de elemento
NIVEIS_DO_TIPO = {
    "Muro": (("nivel_topo", "dfs"), ("nivel_base", "altura")),
    "Escada": (("nivel_inicio", "desnivel_inicio"), ("nivel_fim", "desnivel_fim")),
    # P.6h1: cortina de estacas (topo da viga de coroamento = topo do terreno contido; fundo da escavação)
    "CortinaEstacas": (("nivel_topo", "dfs"), ("nivel_escavacao", "altura_escavacao")),
    # VI.10e7 (D-2917): pé e topo da rampa; os dois mandam na lista de desníveis por vértice
    "Laje": (("nivel_inicio", "rampa"), ("nivel_fim", "rampa")),
}
# campos do par topo/fundo dos elementos «de contenção» (muro e cortina): (nível do fundo, campo da altura)
FUNDO_DO_TIPO = {"Muro": ("nivel_base", "altura"), "CortinaEstacas": ("nivel_escavacao", "altura_escavacao")}


def _tipo(obj: Any) -> str:
    return type(obj).__name__


def _finito(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def nivel_do_dicionario(dados: Any, construir=None, caminho: str = "nivel") -> Any:
    """Dicionário (arquivo, parâmetro do MCP) vira `NivelVinculado`; None fica None. Com `construir` (o construtor
    estrito do arquivo), campo desconhecido é recusado; sem ele, o dicionário estranho fica como está e a validação
    acusa."""
    if dados is None or isinstance(dados, NivelVinculado):
        return dados
    if isinstance(dados, dict):
        if construir is not None:
            return construir(NivelVinculado, dados, caminho)
        if set(dados) <= {"pavimento", "desnivel", "auxiliar"}:
            return NivelVinculado(**dados)
    return dados


def _pavimento(edificio, pavimento_id: str | None):
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    if pav is None:
        raise ValueError(f"o pavimento {pavimento_id or '(vazio)'} não existe")
    return pav


def repeticoes(pav) -> int:
    return pav.repeticoes if isinstance(pav.repeticoes, int) and pav.repeticoes >= 1 else 1


def cota_da_planta(edificio, pavimento_id: str, indice: int = 1) -> float:
    """m: a cota da ocorrência `indice` da planta (a de `Edificio.instancias`)."""
    pav = _pavimento(edificio, pavimento_id)
    if not isinstance(indice, int) or not 1 <= indice <= repeticoes(pav):
        raise ValueError(f"{pav.nome} não tem a ocorrência {indice}")
    return float(pav.cota) + (indice - 1) * float(pav.pe_direito)


def ocorrencia_do_alvo(edificio, nivel: NivelVinculado, pavimento_id: str, indice: int = 1) -> tuple[str, int]:
    """(id do pavimento-alvo, ocorrência dele) que vale para o elemento da planta `pavimento_id`, ocorrência `indice`;
    as regras estão no cabeçalho do módulo."""
    proprio = _pavimento(edificio, pavimento_id)
    n_el = repeticoes(proprio)
    if not isinstance(indice, int) or not 1 <= indice <= n_el:
        raise ValueError(f"{proprio.nome} não tem a ocorrência {indice}")
    alvo = _pavimento(edificio, nivel.pavimento or pavimento_id)
    n_alvo = repeticoes(alvo)
    if alvo.id == proprio.id:
        return alvo.id, indice
    if n_alvo == 1:
        return alvo.id, 1
    if n_el > 1:
        if indice > n_alvo:
            raise ValueError(f"{alvo.nome} tem {n_alvo} ocorrência(s); a ocorrência {indice} de {proprio.nome} não "
                             "tem correspondente")
        return alvo.id, indice
    # D-272 (hipótese): o alvo se repete e o elemento não; a ocorrência mais próxima do pavimento do elemento
    return alvo.id, 1 if float(alvo.cota) >= float(proprio.cota) else n_alvo


def cota(nivel: NivelVinculado, edificio, pavimento_id: str, indice: int = 1) -> float:
    """m: a cota absoluta do nível para o elemento da planta `pavimento_id` (ocorrência `indice`): a cota da ocorrência
    do pavimento-alvo (`ocorrencia_do_alvo`) menos o desnível. `ValueError` se o pavimento ou a ocorrência não existem
    ou o desnível não é número."""
    if not isinstance(nivel, NivelVinculado) or not _finito(nivel.desnivel):
        raise ValueError("nível inválido")
    alvo_id, k = ocorrencia_do_alvo(edificio, nivel, pavimento_id, indice)
    return round(cota_da_planta(edificio, alvo_id, k) - desnivel_auxiliar(edificio, alvo_id, nivel.auxiliar)
                 - float(nivel.desnivel), CASAS)


def desnivel_auxiliar(edificio, pavimento_id: str, numero: int | None) -> float:
    """m (K.10h): o desnível do nível auxiliar `numero` da planta (K.9a, positivo para baixo); None = 0 (a planta)."""
    if numero is None:
        return 0.0
    if not isinstance(numero, int) or isinstance(numero, bool):
        raise ValueError("número do nível auxiliar inválido")
    pav = _pavimento(edificio, pavimento_id)
    aux = next((a for a in getattr(pav, "niveis_auxiliares", []) or [] if a.numero == numero), None)
    if aux is None:
        raise ValueError(f"{pav.nome} não tem o nível auxiliar {numero}")
    return float(aux.desnivel)


# ------------------------------------------------------------------------------------------------- derivados


def vinculados(obj: Any) -> list[tuple[str, str, NivelVinculado]]:
    """[(campo do nível, campo derivado, nível)] dos níveis definidos no elemento."""
    if getattr(obj, "rampa", True) == []:                 # a laje plana (quase todas) não tem níveis de pé e topo
        return []
    return [(n, d, getattr(obj, n)) for n, d in NIVEIS_DO_TIPO.get(_tipo(obj), ())
            if getattr(obj, n, None) is not None]


def cotas_na_ocorrencia(edificio, obj: Any, pavimento_id: str, indice: int = 1) -> dict[str, float]:
    """m: as cotas absolutas do elemento na ocorrência, vinculadas ou não. Muro: "topo" e "base" (fundo da base, sem o
    dente); escada: "inicio" (pé) e "fim" (topo do lance). O campo não vinculado vem do valor do elemento na ocorrência
    (com a exceção H.3, se houver)."""
    from estructo.modelo import pavimento_tipo as pt
    plano = cota_da_planta(edificio, pavimento_id, indice)
    visto = pt.ler(obj, pavimento_id, indice) if isinstance(getattr(obj, "excecoes", None), dict) else obj
    if _tipo(obj) in FUNDO_DO_TIPO:
        nivel_fundo, campo_altura = FUNDO_DO_TIPO[_tipo(obj)]
        topo = (cota(obj.nivel_topo, edificio, pavimento_id, indice) if obj.nivel_topo is not None
                else round(plano - float(visto.dfs), CASAS))
        fundo = getattr(obj, nivel_fundo)
        base = (cota(fundo, edificio, pavimento_id, indice) if fundo is not None
                else round(topo - float(getattr(visto, campo_altura)), CASAS))
        return {"topo": topo, "base": base}
    if _tipo(obj) == "Escada":
        saida = {}
        for chave, nivel, campo in (("inicio", obj.nivel_inicio, "desnivel_inicio"),
                                    ("fim", obj.nivel_fim, "desnivel_fim")):
            saida[chave] = (cota(nivel, edificio, pavimento_id, indice) if nivel is not None
                            else round(plano - float(getattr(visto, campo)), CASAS))
        return saida
    if _tipo(obj) == "Laje":
        if not visto.rampa:
            raise ValueError(f"{obj.nome} não é uma rampa")
        return {chave: cota(nivel, edificio, pavimento_id, indice) if nivel is not None else round(plano - float(d), CASAS)
                for chave, nivel, d in (("inicio", obj.nivel_inicio, max(visto.rampa)), ("fim", obj.nivel_fim, min(visto.rampa)))}
    raise ValueError(f"{_tipo(obj)} não tem níveis vinculados")


def derivados_na_ocorrencia(edificio, obj: Any, pavimento_id: str, indice: int = 1) -> dict[str, float]:
    """Os campos derivados dos níveis definidos, na ocorrência. Muro: dfs = cota da planta − cota do topo; altura (H) =
    cota do topo − cota da base. Escada: desnível = cota da planta − cota do nível."""
    if not vinculados(obj):
        return {}
    plano = cota_da_planta(edificio, pavimento_id, indice)
    c = cotas_na_ocorrencia(edificio, obj, pavimento_id, indice)
    saida = {}
    if _tipo(obj) in FUNDO_DO_TIPO:
        nivel_fundo, campo_altura = FUNDO_DO_TIPO[_tipo(obj)]
        if obj.nivel_topo is not None:
            saida["dfs"] = round(plano - c["topo"], CASAS)
        if getattr(obj, nivel_fundo) is not None:
            saida[campo_altura] = round(c["topo"] - c["base"], CASAS)
    elif _tipo(obj) == "Laje":
        from estructo.modelo.rampas_lancamento import novos_desniveis
        saida["rampa"] = novos_desniveis(obj, plano - c["inicio"], plano - c["fim"])       # ValueError: pé acima do topo
    else:
        if obj.nivel_inicio is not None:
            saida["desnivel_inicio"] = round(plano - c["inicio"], CASAS)
        if obj.nivel_fim is not None:
            saida["desnivel_fim"] = round(plano - c["fim"], CASAS)
    return saida


def _igual(a: Any, b: Any, tol: float) -> bool:
    """O mesmo valor derivado: número com número ou lista de desníveis com lista (rampa)."""
    if isinstance(b, list):
        return isinstance(a, list) and len(a) == len(b) and all(_finito(x) and abs(x - y) <= tol for x, y in zip(a, b))
    return _finito(a) and abs(float(a) - b) <= tol


def sincronizar_elemento(edificio, obj: Any, pavimento_id: str) -> bool:
    """Recalcula os campos derivados do elemento (no próprio objeto, por setattr com valores novos, sem mexer por dentro
    num valor guardado: o rollback do `Historico` depende disso). Devolve se algo mudou. Nível que não se resolve
    (pavimento apagado, ocorrência inexistente) deixa o elemento como está: a validação acusa."""
    from estructo.modelo import pavimento_tipo as pt
    if not vinculados(obj):
        return False
    try:
        pav = _pavimento(edificio, pavimento_id)
        valores = [derivados_na_ocorrencia(edificio, obj, pavimento_id, k) for k in range(1, repeticoes(pav) + 1)]
    except (ValueError, TypeError, AttributeError):
        return False
    mudou = False
    primeiro = valores[0]
    for campo, v in primeiro.items():
        if not _igual(getattr(obj, campo), v, 1e-12):
            setattr(obj, campo, v)
            mudou = True
    excecoes = obj.excecoes if isinstance(obj.excecoes, dict) else {}
    novas = copy.deepcopy(excecoes)
    for k, vk in enumerate(valores[1:], start=2):
        chave = pt.chave(pav.id, k)
        exc = dict(novas.get(chave, {}))
        for campo, v in vk.items():
            if not _igual(v, primeiro[campo], TOL_COTA):
                exc[campo] = v
            else:
                exc.pop(campo, None)
        if exc:
            novas[chave] = exc
        else:
            novas.pop(chave, None)
    if novas != excecoes:
        obj.excecoes = novas
        mudou = True
    return mudou


def _com_niveis(edificio):
    for pav in edificio.pavimentos:
        for obj in (*getattr(pav, "muros", ()), *getattr(pav, "escadas", ()), *getattr(pav, "cortinas", ()),
                    *(x for x in pav.lajes if vinculados(x))):
            yield pav, obj


def sincronizar_niveis(edificio) -> list[str]:
    """Recalcula os campos derivados de todos os muros e escadas vinculados do edifício; devolve os ids que mudaram."""
    return [obj.id for pav, obj in _com_niveis(edificio) if sincronizar_elemento(edificio, obj, pav.id)]


# ------------------------------------------------------------------------------------------------- validação


def _texto_cota(v: float) -> str:
    return f"{v:.3f}".replace(".", ",")


ROTULOS_NIVEL = {"nivel_topo": "do topo", "nivel_base": "da base", "nivel_escavacao": "do fundo da escavação", "nivel_inicio": "onde a escada nasce",
                 "nivel_fim": "onde a escada morre"}
ROTULOS_NIVEL_RAMPA = {"nivel_inicio": "do pé da rampa", "nivel_fim": "do topo da rampa"}


def validar_niveis(edificio, obj: Any, pavimento_id: str, base: str) -> list:
    """Nível bem formado (NivelVinculado com desnível número; pavimento None ou existente; a ocorrência resolve, em
    cada ocorrência da planta do elemento); com tudo resolvido, a geometria em cada ocorrência: no muro, a base abaixo
    do topo e H > h; na escada, o nível onde nasce abaixo do nível onde morre."""
    from estructo.modelo import ERRO, Problema
    nome = getattr(obj, "nome", "") or _tipo(obj)
    p: list = []
    pares = NIVEIS_DO_TIPO.get(_tipo(obj), ())
    algum = False
    for campo, _derivado in pares:
        nv = getattr(obj, campo, None)
        if nv is None:
            continue
        algum = True
        rotulo = (ROTULOS_NIVEL_RAMPA if _tipo(obj) == "Laje" else ROTULOS_NIVEL)[campo]
        if not isinstance(nv, NivelVinculado) or not _finito(nv.desnivel) or not (
                nv.pavimento is None or isinstance(nv.pavimento, str)) or not (
                nv.auxiliar is None or (isinstance(nv.auxiliar, int) and not isinstance(nv.auxiliar, bool))):
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: nível {rotulo} inválido."))
            continue
        if nv.pavimento is not None and not any(x.id == nv.pavimento for x in edificio.pavimentos):
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: o pavimento do nível {rotulo} não existe."))
            continue
        try:
            pav = _pavimento(edificio, pavimento_id)
            for k in range(1, repeticoes(pav) + 1):
                cota(nv, edificio, pavimento_id, k)
        except ValueError as erro:
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: nível {rotulo}: {erro}."))
    if p or not algum:
        return p
    pav = _pavimento(edificio, pavimento_id)
    for k in range(1, repeticoes(pav) + 1):
        onde = f" (ocorrência {k})" if repeticoes(pav) > 1 else ""
        try:
            c = cotas_na_ocorrencia(edificio, obj, pavimento_id, k)
        except (ValueError, TypeError):
            continue
        if _tipo(obj) == "Muro":
            if c["base"] >= c["topo"] - TOL_COTA:
                p.append(Problema(ERRO, f"{base}.nivel_base", f"{nome}{onde}: a base (cota {_texto_cota(c['base'])}) "
                                                              f"tem de ficar abaixo do topo (cota "
                                                              f"{_texto_cota(c['topo'])})."))
            elif _finito(obj.altura_base) and c["topo"] - c["base"] <= float(obj.altura_base) + TOL_COTA:
                p.append(Problema(ERRO, f"{base}.nivel_base", f"{nome}{onde}: a altura H = "
                                                              f"{_texto_cota(c['topo'] - c['base'])} m entre a base e "
                                                              f"o topo tem de ser maior que a altura da base h = "
                                                              f"{_texto_cota(float(obj.altura_base))} m."))
        elif _tipo(obj) == "CortinaEstacas":
            if c["base"] >= c["topo"] - TOL_COTA:
                p.append(Problema(ERRO, f"{base}.nivel_escavacao", f"{nome}{onde}: o fundo da escavação (cota "
                                                                   f"{_texto_cota(c['base'])}) tem de ficar abaixo do "
                                                                   f"topo (cota {_texto_cota(c['topo'])})."))
        elif _tipo(obj) == "Laje":
            if c["inicio"] >= c["fim"] - TOL_COTA:
                p.append(Problema(ERRO, f"{base}.nivel_inicio", f"{nome}{onde}: o pé da rampa (cota {_texto_cota(c['inicio'])}) "
                                                                f"tem de ficar abaixo do topo (cota {_texto_cota(c['fim'])})."))
        elif c["inicio"] >= c["fim"] - TOL_COTA:
            p.append(Problema(ERRO, f"{base}.nivel_inicio", f"{nome}{onde}: o nível onde a escada nasce (cota "
                                                            f"{_texto_cota(c['inicio'])}) tem de ficar abaixo do nível "
                                                            f"onde ela morre (cota {_texto_cota(c['fim'])})."))
    return p


# ------------------------------------------------------------------------------------------------- comando de domínio


def vincular_niveis(edificio, ident: str, **niveis: Any):
    """Comando de domínio (nome estável, parâmetros serializáveis, PLANEJAMENTO 10.1): define os níveis do muro
    (`nivel_topo`, `nivel_base`) ou da escada e da rampa (`nivel_inicio`, `nivel_fim`), cada um um dicionário {"pavimento": id ou
    None, "desnivel": m} ou None (sem vínculo). Devolve a `Diferenca` (o `Historico` executa, valida e desfaz); os
    campos derivados saem já sincronizados."""
    from estructo.modelo import comandos as cmd
    tipo, _pav, _k, _obj = cmd.localizar(edificio, ident)
    permitidos = {n for n, _ in NIVEIS_DO_TIPO.get(tipo, ())}
    if not permitidos:
        raise cmd.ComandoRecusado(f"{tipo} não tem níveis vinculados")
    if tipo == "Laje" and not _obj.rampa:
        raise cmd.ComandoRecusado(f"{_obj.nome} não é uma rampa: laje plana não tem pé nem topo")
    estranhos = set(niveis) - permitidos
    if estranhos:
        raise cmd.ComandoRecusado(f"níveis que o {tipo.lower()} não tem: {sorted(estranhos)}")
    campos = {}
    for nome, valor in niveis.items():
        nv = nivel_do_dicionario(valor)
        if nv is not None and not isinstance(nv, NivelVinculado):
            raise cmd.ComandoRecusado(f"{nome}: esperado {{'pavimento': id ou None, 'desnivel': m}} ou None")
        campos[nome] = nv
    return cmd.alterar(edificio, ident, **campos)
