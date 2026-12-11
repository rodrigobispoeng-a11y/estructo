"""Etapas do «Gerar detalhamento» que mudam o modelo antes de montar as folhas (fase GD, Eng. Rodrigo, 11/12/2026).
Sem Qt.

Fluxo definido pelo Eng. Rodrigo: o processamento global calcula e arma todos os elementos com o desenho rápido; o
engenheiro confere, cota as fôrmas, põe notas, lança as RPUs e confere as flechas; o «Gerar detalhamento», por
etapas, faz o acabamento (refino dos textos, cabos de protensão, 3D, renders) e monta as folhas
(`desenho.gerar_folhas`).

- Protensão (GD.2): os cabos das lajes pelas RPUs e as vigas protendidas com os cabos (`protensao.gerar_cabos
  .do_edificio`, a mesma função do botão dos editores), preservando o que foi editado à mão. O hiperestático de
  protensão entra nos esforços pelo pórtico do global (VI.10b3d): RPU lançada ou mudada depois do último processamento
  deixa os esforços sem ele. D-1990 (hipótese adotada): aviso, sem bloquear.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo.modelo import comandos as cm

PROTENSAO = "protensao"


@dataclass
class ResultadoEtapa:
    diferenca: cm.Diferenca
    avisos: list[str] = field(default_factory=list)


def tem_protensao(edificio, pavimentos=None) -> bool:
    """O edifício tem RPU com dois pontos ou viga protendida nos pavimentos escolhidos (ids; None = todos)?"""
    from estructo.modelo import elementos as el
    for p in edificio.pavimentos:
        if pavimentos is not None and p.id not in pavimentos:
            continue
        if any(len(r.pontos) >= 2 for r in p.rpus) or any(el.viga_protendida(v) for v in p.vigas):
            return True
    return False


def rpus_depois_do_global(edificio, assinaturas_do_global: dict | None, criterios=(), pavimentos=None) -> list[str]:
    """D-1990: os nomes dos pavimentos com RPU cuja planta mudou depois do último processamento global
    (`assinaturas_do_global`: `processamento.assinaturas` ao fim dele; a assinatura da planta leva as RPUs e os
    cabos), ou todos os que têm RPU quando não se sabe (None: sem global nesta sessão). Chamada ANTES de gerar os
    cabos."""
    from estructo import processamento as prc
    atuais = prc.assinaturas(edificio, criterios) if assinaturas_do_global is not None else {}
    nomes = []
    for p in edificio.pavimentos:
        if pavimentos is not None and p.id not in pavimentos:
            continue
        if not any(len(r.pontos) >= 2 for r in p.rpus):
            continue
        if assinaturas_do_global is None or atuais.get(p.id) != assinaturas_do_global.get(p.id):
            nomes.append(p.nome)
    return nomes


def protensao(projeto, edificio, pavimentos=None, grelhas=None, aviso=None,
              assinaturas_do_global: dict | None = None) -> ResultadoEtapa:
    """Etapa Protensão (GD.2): os cabos do edifício numa diferença só (um desfazer), com o aviso da D-1990 primeiro.
    `grelhas`: {id do pavimento: ProcessamentoGrelha} do último global (a que falta é resolvida); `aviso(texto)`:
    andamento; `assinaturas_do_global`: as do fim do último global (D-1990; None = sem global conhecido)."""
    from estructo.protensao import gerar_cabos as gc
    avisos: list[str] = []
    if not tem_protensao(edificio, pavimentos):
        return ResultadoEtapa(cm.Diferenca(), avisos)
    depois = rpus_depois_do_global(edificio, assinaturas_do_global, getattr(projeto, "criterios", ()) or (),
                                   pavimentos)
    if depois:
        quando = ("mudada depois do último processamento global" if assinaturas_do_global is not None
                  else "sem processamento global nesta sessão")
        avisos.append("Protensão: " + ", ".join(depois) + f": planta com RPU {quando}; os esforços podem estar sem o "
                      "hiperestático de protensão de agora. Reprocesse antes de emitir (D-1990).")
    if aviso is not None:
        aviso("Gerando os cabos de protensão…")
    dif = gc.do_edificio(projeto, edificio, pavimentos=pavimentos, grelhas=grelhas, aviso=avisos.append)
    return ResultadoEtapa(dif, avisos)
