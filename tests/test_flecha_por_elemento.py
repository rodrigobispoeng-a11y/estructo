"""C.10.1b: migração das sobrescritas da flecha limite (DUVIDAS D-06, decisão do Eng. Rodrigo em 05/11/2026).

Oráculo (manual, da regra decidida): no formato provisório versão 1 uma sobrescrita de
`flecha_denominador` valia para vigas e lajes. Ao ler um arquivo versão 1 com sobrescrita(s) dessa
chave e nenhuma de `flecha_denominador_vigas`, cada uma ganha uma cópia para vigas, com id novo e
mesmo valor, escopo, alvo, autor e data, e sai UM aviso de leitura. Assim o valor efetivo de vigas
e de lajes depois da leitura é o mesmo que o arquivo antigo dava aos dois. Arquivo que já tem a
chave de vigas, ou que está na versão 2 (gravado depois da separação), não é migrado.
"""
import json

from estructo import criterios as cr
from estructo.modelo import Criterio, Edificio, Obra, Projeto
from estructo.modelo import biblioteca as bib
from estructo.modelo.arquivo_provisorio import abrir, de_dicionario, para_dicionario, salvar


def _projeto(criterios):
    e = Edificio("Torre")
    return Projeto(obra=Obra("X"), edificios=[e], criterios=criterios(e.id))


def _versao_1(projeto):
    dados = para_dicionario(projeto)
    dados["versao_formato"] = 1        # arquivo gravado antes do C.10.1b
    return dados


def _antigas(id_edificio):
    return [Criterio("gama_c", 1.5, "escritório"),
            Criterio("flecha_denominador", 300.0, "escritório", "", "R. Bispo", "01/10/2026"),
            Criterio("flecha_denominador", 350.0, "edifício", id_edificio, "R. Bispo", "02/10/2026")]


def test_arquivo_antigo_copia_flecha_para_vigas_com_aviso(tmp_path):
    projeto = _projeto(_antigas)
    caminho = tmp_path / "antigo.estructo.json"
    caminho.write_text(json.dumps(_versao_1(projeto)), encoding="utf-8")
    avisos: list[str] = []
    lido = abrir(caminho, avisos)
    assert len(avisos) == 1
    assert "copiada" in avisos[0] and "vigas" in avisos[0] and "D-06" in avisos[0] and avisos[0].startswith("2 ")
    lajes = [c for c in lido.criterios if c.chave == "flecha_denominador"]
    vigas = [c for c in lido.criterios if c.chave == "flecha_denominador_vigas"]
    assert len(lajes) == len(vigas) == 2
    for antiga, copia in zip(lajes, vigas):
        assert (copia.valor, copia.escopo, copia.alvo, copia.autor, copia.data) == \
            (antiga.valor, antiga.escopo, antiga.alvo, antiga.autor, antiga.data)
        assert copia.id != antiga.id
    ids = [c.id for c in lido.criterios]
    assert len(ids) == len(set(ids))
    # ordem: a cópia logo após a original; os demais critérios intactos
    assert [c.chave for c in lido.criterios] == ["gama_c", "flecha_denominador", "flecha_denominador_vigas",
                                                 "flecha_denominador", "flecha_denominador_vigas"]
    # valor efetivo igual ao que o arquivo antigo dava aos dois tipos
    e = lido.edificios[0].id
    for chave in ("flecha_denominador", "flecha_denominador_vigas"):
        assert cr.valor_efetivo(chave, lido.criterios, lido.norma).valor == 300.0
        assert cr.valor_efetivo(chave, lido.criterios, lido.norma, edificio=e).valor == 350.0


def test_arquivo_antigo_sem_flecha_nao_migra_nem_avisa():
    projeto = _projeto(lambda e: [Criterio("gama_c", 1.5, "escritório")])
    avisos: list[str] = []
    lido = de_dicionario(_versao_1(projeto), avisos)
    assert avisos == []
    assert lido.criterios == projeto.criterios


def test_arquivo_com_as_duas_chaves_nao_duplica():
    projeto = _projeto(lambda e: [Criterio("flecha_denominador", 300.0, "escritório"),
                                  Criterio("flecha_denominador_vigas", 400.0, "escritório")])
    avisos: list[str] = []
    lido = de_dicionario(_versao_1(projeto), avisos)
    assert avisos == [] and lido.criterios == projeto.criterios
    assert cr.valor_efetivo("flecha_denominador_vigas", lido.criterios, lido.norma).valor == 400.0


def test_arquivo_novo_so_com_lajes_nao_migra(tmp_path):
    # versão 2: sobrescrita só de lajes é intencional e continua só de lajes na reabertura
    projeto = _projeto(lambda e: [Criterio("flecha_denominador", 300.0, "escritório")])
    caminho = salvar(projeto, tmp_path / "novo.estructo.json")
    assert json.loads(caminho.read_text(encoding="utf-8"))["versao_formato"] == 2
    avisos: list[str] = []
    lido = abrir(caminho, avisos)
    assert avisos == [] and lido == projeto
    assert cr.valor_efetivo("flecha_denominador_vigas", lido.criterios, lido.norma).valor == 250.0


def test_sem_lista_de_avisos_migra_igual():
    lido = de_dicionario(_versao_1(_projeto(_antigas)))
    assert sum(c.chave == "flecha_denominador_vigas" for c in lido.criterios) == 2


# --- bibliotecas do escritório ---

def _biblioteca_v1(tmp_path, criterios):
    caminho = tmp_path / ("antiga" + bib.EXTENSAO)
    caminho.write_text(json.dumps({"formato": bib.FORMATO, "versao_formato": 1,
                                   "biblioteca": {"nome": "Escritório", "criterios": criterios}}),
                       encoding="utf-8")
    return caminho


def test_biblioteca_antiga_copia_flecha_para_vigas_com_aviso(tmp_path):
    caminho = _biblioteca_v1(tmp_path, [{"chave": "flecha_denominador", "valor": 300.0, "autor": "R", "id": "a"}])
    avisos: list[str] = []
    lida = bib.abrir(caminho, avisos)
    assert len(avisos) == 1 and "D-06" in avisos[0]
    assert [(c.chave, c.valor, c.escopo, c.autor) for c in lida.criterios] == [
        ("flecha_denominador", 300.0, "escritório", "R"), ("flecha_denominador_vigas", 300.0, "escritório", "R")]
    assert lida.criterios[1].id != "a"


def test_biblioteca_antiga_com_as_duas_chaves_ou_sem_flecha_nao_migra(tmp_path):
    for criterios in ([{"chave": "flecha_denominador", "valor": 300.0},
                       {"chave": "flecha_denominador_vigas", "valor": 400.0}],
                      [{"chave": "gama_c", "valor": 1.5}]):
        avisos: list[str] = []
        lida = bib.abrir(_biblioteca_v1(tmp_path, criterios), avisos)
        assert avisos == [] and len(lida.criterios) == len(criterios)


def test_biblioteca_nova_so_com_lajes_nao_migra(tmp_path):
    b = bib.Biblioteca("x", [], [Criterio("flecha_denominador", 300.0, "escritório")])
    caminho = bib.salvar(b, tmp_path / ("nova" + bib.EXTENSAO))
    avisos: list[str] = []
    assert bib.abrir(caminho, avisos) == b and avisos == []
