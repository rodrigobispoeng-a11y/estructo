## 25/12/2026 — MET.29d: viga na alma do pilar, viga em viga e vigas opostas diferentes

- «Ligações do projeto» acha, agrupa, dimensiona e leva ao 3D a viga na alma do pilar e a viga em viga, com os esforços do pórtico. Só entra o nó em que alguma ligação da calculadora cabe com as medidas usuais; nos
  outros a lista diz o motivo.
- Vigas opostas de perfis ou níveis diferentes na mesma conta, cada uma com o seu detalhe (D-3266). Separar deixa cada viga com o detalhe dela, e juntar de novo o devolve.
- Macros do 3D: enrijecedores atrás da alma, viga que entra entre as mesas do pilar, largura exata entre as mesas e parafusos comuns às duas chapas postos uma vez só, também quando só parte deles é comum.
- Mudar uma viga refaz também a ligação do outro lado do apoio, que sozinha ficava sem os parafusos comuns.
- Junta o #2447 (viga inclinada e pilar U), que mexia nas mesmas funções das macros; saiu de `pecas_e_conjuntos.py` um import que ele deixou sem uso.
- Testes novos em `test_ligacoes_do_projeto_met29d.py`, com medidas à mão (chapa encostada na alma, recorte de 20 × 90 mm, ponta da viga antes das mesas, parafusos contados). Mudaram os três testes que
  diziam que a alma e a viga em viga não iam ao 3D.
- Revisão: dois defeitos corrigidos com teste (os parafusos comuns, acima, e a releitura que dava a todos os nós o nível do primeiro).
- O chanfro dos enrijecedores do cálculo (MET.14g) vai ao 3D.
- Pendências: raio do canto do recorte no 3D, na prancha e no CNC; cantoneiras e nó de treliça ainda sem macro no 3D; viga em perfil U na alma ou em viga.
