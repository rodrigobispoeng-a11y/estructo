## 27/11/2026 — Q.5e Edição da treliça do bloco pelos comandos de domínio

O que mudou:
- `estructo/fundacoes/blocos/edicao_trelica.py`: `EdicaoBarra` (desligar, ligar, acrescentar; extremos por id de nó ou
  de pilar, tipo da barra) e `aplicar(modelo, edicoes)`. A treliça é montada de novo em cada combinação, então a
  edição guarda nomes de nós, não índices; operação que não acha o nó ou a barra numa combinação vira aviso.
- `bielas.montar` aplica a edição do contrato (`Bloco.edicao_trelica`); quem decide se fecha é o `resolver`
  (mecanismo recusado com o resíduo, como antes).
- Modelo: `BlocoEstacas.edicao_trelica` (lista de dicionários, gravada no arquivo), levada ao contrato por
  `para_contrato`; fora da cópia de propriedades (cita os pilares do bloco).
- Comandos de domínio `editar_trelica_bloco(edificio, bloco_id, acao, de, para, tipo)` e
  `limpar_edicao_trelica(edificio, bloco_id)`, com desfazer pelo `Historico`.

Testes (`tests/test_blocos_edicao_trelica.py`), oráculo à mão pelo método dos nós: 4 estacas, Nd = 2000 kN, d = 1,00 m;
automática 325 kN por lado (Blévot); editada com os tirantes de lado desligados e as duas diagonais acrescentadas,
500·0,65·√2/1,00 = 459,62 kN em cada diagonal, nas soluções elástica e de mínimo aço. Biela P1–E1 desligada vira
mecanismo e é recusada.

Pendências: a tela de edição (clicar na barra no visualizador) fica para o Q.8b.
