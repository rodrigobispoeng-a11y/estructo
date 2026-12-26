"""Revisão do código, item M2 (10/12/2026): o leitor de laudos de sondagem tem uma cópia só.

Antes, `sapatas/sapatacalc/sondagem.py` e `cortinas/motor/sondagem.py` tinham ~1.300 linhas cada, iguais a menos do
nome do bloco nas mensagens de `validar_sondagem` ('boring' na sapata, 'furo' na cortina). Agora as duas reexportam
`estructo.fundacoes.sondagem`. Oráculo: as mensagens que cada cópia antiga dava (copiadas do código de 09/12).
"""

import pytest

from estructo.fundacoes import sondagem as comum
from estructo.fundacoes.cortinas.motor import sondagem as da_cortina
from estructo.fundacoes.sapatas.sapatacalc import sondagem as da_sapata

FURO = {"name": "SP-01", "nspt": [[1.0, 3], [2.0, 5]],
        "layers": [{"top": 0.0, "bottom": 2.0, "description": "argila", "type": None}],
        "water_depth": None, "dry": False, "source": ""}


def test_as_duas_entradas_usam_a_mesma_logica():
    for nome in ("ler_laudo", "contar_paginas", "para_dict", "de_dict", "imagem_do_laudo", "caixas_da_pagina",
                 "profundidade", "Sondagem", "CamadaLida", "Leitura"):
        assert getattr(da_sapata, nome) is getattr(comum, nome), nome
        assert getattr(da_cortina, nome) is getattr(comum, nome), nome
    assert da_sapata.ROCHAS is comum.ROCHAS and da_cortina.TIPOS_CAMADA is comum.TIPOS_CAMADA


def test_nenhuma_copia_grande_sobrou():
    from pathlib import Path
    for m in (da_sapata, da_cortina):
        assert len(Path(m.__file__).read_text(encoding="utf-8").splitlines()) < 40, m.__file__


@pytest.mark.parametrize("modulo, bloco", [(da_sapata, "boring"), (da_cortina, "furo")])
@pytest.mark.parametrize("muda, mensagem", [
    ({"dry": True, "water_depth": 1.0}, "{b}: furo declarado seco não pode ter nível d'água."),
    ({"nspt": [[2.0, 1], [1.0, 1]]}, "{b}.nspt: profundidades crescentes e maiores que zero."),
    ({"name": ""}, "{b}.name: texto de até 1000 caracteres, obrigatório."),
    ({"dry": 1}, "{b}.dry: declare se o furo é seco (true/false)."),
])
def test_mensagens_com_o_nome_do_bloco_de_cada_programa(modulo, bloco, muda, mensagem):
    with pytest.raises(ValueError) as erro:
        modulo.validar_sondagem({**FURO, **muda})
    assert str(erro.value) == mensagem.format(b=bloco)


def test_furo_valido_passa_nas_duas():
    assert da_sapata.validar_sondagem(dict(FURO)) == FURO
    assert da_cortina.validar_sondagem(dict(FURO)) == FURO
