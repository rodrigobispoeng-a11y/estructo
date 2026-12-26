"""P.6g3: aplicação Escada no editor (Armaduras › Editor › Aplicações › Escada), parte sem Qt.

Os dados do detalhe (`DadosEscada`) são a escada do modelo, o cobrimento, o arranjo (`escada_lisa.ParametrosEscada`:
bitolas, espaçamentos e a fração da negativa, os ajustes manuais da aplicação) e o multiplicador (as repetições do
pavimento). Ficam gravados no documento (`aplicacao["dados"]`), como no muro (P.6c5b), para a reconciliação:

- `novo` desenha (`escada_desenho.documento` com `escada_lisa.armar`) e grava os dados;
- `refazer` é o comando com desfazer que troca os objetos gerados pelos dos dados novos; o que foi desenhado à mão
  fica, e mudança feita à mão num objeto gerado se perde ao refazer (D-153, como no muro e na sapata);
- `diferencas` diz o que mudou entre os dados do detalhe e os de hoje do modelo ("escada", "cobrimento",
  "multiplicador", "apoios": os apoios no corte A-A, `escada_apoios`, P.6g3a). O arranjo é ajuste do detalhe, não do modelo: atualizar do modelo mantém o arranjo do detalhe
  (`dados_da_escada(..., parametros=)`).

P.12c-escada4: na escada lisa reta a armação vem do motor da calculadora (`escada_lisa_dimensionamento`, D-891 item
9), com as posições da rotina de escadas; nos outros tipos continua a de partida por arranjo (D-266/D-352).
"""
from __future__ import annotations

import copy
import json
from dataclasses import asdict, dataclass, field, fields

from estructo.aplicacoes import escada_apoios as eap
from estructo.aplicacoes import escada_lisa as el
from estructo.desenho import documento as dd

ESCALAS = (20, 25, 50)
BITOLAS_MM = (5.0, 6.3, 8.0, 10.0, 12.5, 16.0, 20.0)       # NBR 7480
CAMPOS_PARAMETROS = tuple(f.name for f in fields(el.ParametrosEscada))
CAMPOS_RECONCILIACAO = ("escada", "cobrimento", "multiplicador", "apoios", "fck")


@dataclass
class DadosEscada:
    escada: object                                          # `modelo.elementos.Escada`
    cobrimento: float                                       # m
    parametros: el.ParametrosEscada = field(default_factory=el.ParametrosEscada)
    multiplicador: int = 1
    apoios: tuple = ()                                      # `escada_apoios.ApoioNoCorte` do corte A-A (P.6g3a)
    fck: float | None = None                                # MPa, para o ℓb da rotina de escadas (D-541)


def validar_parametros(p: el.ParametrosEscada) -> list[str]:
    erros = []
    for nome in ("bitola_principal", "bitola_negativa", "bitola_distribuicao"):
        if getattr(p, nome) not in BITOLAS_MM:
            erros.append(f"{nome}: bitola fora da NBR 7480 ({getattr(p, nome)})")
    for nome in ("espacamento_principal", "espacamento_negativa", "espacamento_distribuicao"):
        if not 0.05 <= getattr(p, nome) <= 0.50:
            erros.append(f"{nome}: espaçamento entre 5 e 50 cm")
    if p.bitola_reforco not in BITOLAS_MM:
        erros.append(f"bitola_reforco: bitola fora da NBR 7480 ({p.bitola_reforco})")
    if not 0.05 <= p.espacamento_reforco <= 0.50:
        erros.append("espacamento_reforco: espaçamento entre 5 e 50 cm")
    if not 0.20 <= p.perna_reforco <= 2.00:
        erros.append("perna_reforco: entre 0,20 e 2,00 m")
    for nome in ("bitola_transversal", "bitola_patamar", "bitola_estribo", "bitola_porta_estribo", "bitola_ligacao"):
        if getattr(p, nome) not in BITOLAS_MM:
            erros.append(f"{nome}: bitola fora da NBR 7480 ({getattr(p, nome)})")
    if not 0.05 <= p.espacamento_estribo <= 0.50:
        erros.append("espacamento_estribo: espaçamento entre 5 e 50 cm")
    if not 0.05 <= p.espacamento_patamar <= 0.50:
        erros.append("espacamento_patamar: espaçamento entre 5 e 50 cm")
    if not 0.10 <= p.ancoragem_laje <= 2.00:
        erros.append("ancoragem_laje: entre 0,10 e 2,00 m")
    if not 0.05 <= p.perna_viga <= 1.00:
        erros.append("perna_viga: entre 0,05 e 1,00 m")
    if not 0.10 <= p.fracao_negativa <= 0.50:
        erros.append("fracao_negativa: entre 0,10 e 0,50 do vão")
    if not 0.0 <= p.extensao_negativa <= 10.0:
        erros.append("extensao_negativa: entre 0 e 10 m")
    return erros


def para_dict(d: DadosEscada) -> dict:
    erros = validar_parametros(d.parametros)
    if erros:
        raise ValueError("; ".join(erros))
    return {"escada": asdict(d.escada), "cobrimento": float(d.cobrimento), "parametros": asdict(d.parametros),
            "multiplicador": int(d.multiplicador), "apoios": eap.para_lista(d.apoios),
            **({"fck": float(d.fck)} if d.fck is not None else {})}


def _construtor(cls, dados, caminho):
    if not isinstance(dados, dict):
        raise ValueError(f"{caminho}: esperado objeto")
    desconhecidos = set(dados) - set(cls.__dataclass_fields__)
    if desconhecidos:
        raise ValueError(f"{caminho}: campos desconhecidos {sorted(desconhecidos)}")
    return cls(**dados)


def de_dict(dados: dict) -> DadosEscada:
    """Leitura estrita de `para_dict` (campo desconhecido é erro)."""
    from estructo.modelo.elementos import construir_escada
    if not isinstance(dados, dict):
        raise ValueError("dados da escada: esperado objeto")
    desconhecidos = set(dados) - {"escada", "cobrimento", "parametros", "multiplicador", "apoios", "fck"}
    if desconhecidos:
        raise ValueError(f"dados da escada: campos desconhecidos {sorted(desconhecidos)}")
    try:
        escada = construir_escada(copy.deepcopy(dados["escada"]), _construtor)
        par = _construtor(el.ParametrosEscada, dict(dados.get("parametros") or {}), "parametros")
        d = DadosEscada(escada, float(dados["cobrimento"]), par, int(dados.get("multiplicador", 1)),
                        eap.de_lista(dados.get("apoios", [])),
                        float(dados["fck"]) if dados.get("fck") is not None else None)
    except (KeyError, TypeError) as erro:
        raise ValueError(f"dados da escada: escada ou arranjo inválidos ({erro})") from erro
    erros = validar_parametros(d.parametros)
    if erros:
        raise ValueError("; ".join(erros))
    return d


def dados_da_escada(edificio, pavimento, escada, parametros: el.ParametrosEscada | None = None) -> DadosEscada:
    """Os dados de hoje do modelo: a escada (cópia), o cobrimento do edifício para a escada e as repetições do
    pavimento; `parametros` = o arranjo a manter (o do detalhe), None = o de hoje: na escada lisa reta, pelo cálculo
    (P.12c-escada4, `escada_lisa_dimensionamento`), senão o de partida. Arranjo do detalhe marcado `calculado` (não
    ajustado à mão) é refeito pelo cálculo com a escada de hoje."""
    apoios, _avisos = eap.apoios_no_corte(edificio, pavimento, escada)
    cob, fck = el.cobrimento_da_escada(edificio), float(edificio.fck_do_pavimento(pavimento))
    if parametros is None or parametros.calculado:
        from estructo.aplicacoes import escada_lisa_dimensionamento as edim
        base = parametros if parametros is not None else el.ParametrosEscada()
        dim = edim.dimensionar(escada, apoios, cob, fck, base)
        if dim is not None and dim.parametros is not None:
            parametros = dim.parametros
        elif parametros is not None:            # deixou de ter cálculo (tipo, patamar): volta à partida
            parametros = el.ParametrosEscada()
    return DadosEscada(copy.deepcopy(escada), cob,
                       parametros if parametros is not None else el.ParametrosEscada(),
                       max(1, int(getattr(pavimento, "repeticoes", 1) or 1)), apoios, fck)


def avisos_do_calculo(edificio, pavimento, escada) -> list[str]:
    """Os avisos do cálculo da escada (P.12c-escada4): flecha, cortante, cargas adotadas e extensão do negativo."""
    from estructo.aplicacoes import escada_lisa_dimensionamento as edim
    apoios, _avisos = eap.apoios_no_corte(edificio, pavimento, escada)
    dim = edim.dimensionar(escada, apoios, el.cobrimento_da_escada(edificio),
                           float(edificio.fck_do_pavimento(pavimento)))
    return [] if dim is None else list(dim.avisos)


def novo(d: DadosEscada, escala: int | None = None) -> dd.DocumentoDesenho:
    """O detalhe da escada com os dados gravados; o multiplicador «nX» ao lado do nome (P.7q)."""
    from estructo.aplicacoes import escada_desenho as ed
    from estructo.aplicacoes.indicacoes import marcar_multiplicador
    if escala is not None and escala not in ESCALAS:
        raise ValueError("escala da escada deve ser 1:20, 1:25 ou 1:50")
    dados = para_dict(d)
    doc = ed.documento(d.escada, el.armar(d.escada, d.cobrimento, d.parametros, d.apoios, d.fck), escala or ed.ESCALA,
                      apoios=d.apoios)
    doc.multiplicador = max(1, int(d.multiplicador))
    marcar_multiplicador(doc)
    doc.aplicacao.update({"dados": dados, "escala": escala, "objetos": [o.id for o in doc.objetos]})
    return doc


def dados(doc: dd.DocumentoDesenho) -> DadosEscada:
    return de_dict(doc.aplicacao.get("dados"))


def refazer(doc: dd.DocumentoDesenho, d: DadosEscada, escala: int | None = None):
    """Comando com desfazer (como `muro_desenho.refazer`): troca os objetos gerados pelos dos dados `d`."""
    from estructo.desenho import comandos_documento as cd
    try:
        novo_doc = novo(d, escala)
    except ValueError as erro:
        raise cd.ComandoRecusado(str(erro)) from erro
    gerados = set(doc.aplicacao.get("objetos", [])) if doc.aplicacao.get("tipo") == "escada" else set()
    apagados = tuple(cd.EntradaDocumento(o.id, k, o) for k, o in enumerate(doc.objetos) if o.id in gerados)
    restam = len(doc.objetos) - len(apagados)
    criados = tuple(cd.EntradaDocumento(o.id, restam + i, o) for i, o in enumerate(novo_doc.objetos))
    numeros = {n.numero for n in doc.niveis}
    niveis_ = copy.deepcopy(doc.niveis) + [n for n in novo_doc.niveis if n.numero not in numeros]
    props = (("niveis", copy.deepcopy(doc.niveis), niveis_), ("escala", doc.escala, novo_doc.escala),
             ("multiplicador", doc.multiplicador, novo_doc.multiplicador),
             ("aplicacao", copy.deepcopy(doc.aplicacao), novo_doc.aplicacao))
    return cd.DiferencaDocumento(f"Escada {d.escada.nome}", doc.id, criados=criados, apagados=apagados,
                                 propriedades=props)


def diferencas(doc: dd.DocumentoDesenho, d: DadosEscada) -> list[str]:
    """O que mudou entre os dados do detalhe e os de hoje (`d`), pela forma gravada (JSON), sem o arranjo (ajuste do
    detalhe). Documento que não é de escada ou sem dados: ["documento"]."""
    app = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
    if app.get("tipo") != "escada" or not isinstance(app.get("dados"), dict):
        return ["documento"]
    antes = json.loads(json.dumps(app["dados"]))
    agora = json.loads(json.dumps(para_dict(DadosEscada(d.escada, d.cobrimento, el.ParametrosEscada(**{
        k: v for k, v in antes.get("parametros", {}).items() if k in CAMPOS_PARAMETROS}), d.multiplicador, d.apoios,
        d.fck))))
    return [c for c in CAMPOS_RECONCILIACAO if antes.get(c) != agora.get(c)]


def documentos_da_escada(edificio, escada_id: str) -> list[dd.DocumentoDesenho]:
    """Os detalhes da escada gravados no edifício."""
    return [doc for doc in getattr(edificio, "documentos", ())
            if isinstance(doc.aplicacao, dict) and doc.aplicacao.get("tipo") == "escada"
            and isinstance(doc.aplicacao.get("dados"), dict)
            and (doc.aplicacao["dados"].get("escada") or {}).get("id") == escada_id]
