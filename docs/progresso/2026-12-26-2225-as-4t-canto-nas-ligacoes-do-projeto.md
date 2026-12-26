## 26/12/2026 — AS.4t: canto da treliça nas «Ligações do projeto» e no 3D

- O canto do banzo curvo em perfil I com o montante ou o pilar aparece na lista, com a inclinação, os perfis e os esforços do modelo, e se calcula na calculadora «Ligação
  metálica» ligada ao nó. «Importar ligações» põe a chapa de topo e a de nó de uma vez nos dois lados da tesoura. D-4064.
- O aviso ACO-08, o «LIGAÇÃO SEM VERIFICAÇÃO» da folha e o aviso do relatório saem só no canto com cálculo aceito e 3D igual a ele.
- Enrijecedor do pilar na viga inclinada com chapa de topo: agora na altura em que as mesas chegam à chapa, como na conta.
- Importação: valor que a macro não aceita vira motivo na lista, e não uma importação vazia.
- Testes: `test_canto_nas_ligacoes_do_projeto_as4t.py` (ângulo e equilíbrio à mão; chapas, furos, enrijecedores e solda do 3D contra a geometria da análise, com cantoneira,
  tubo e pilar) e `test_canto_nas_ligacoes_tela_as4t.py`.
- Roteiro: `tools/bench/capturar_as4t.py`.
- Revisão independente: três erros corrigidos com teste (a viga curva calculada ficava no aviso; a reimportação que não cabia num canto apagava uma das chapas dele; treliça em
  tubo do outro lado do apoio passava sem motivo), mais o pé curto da chapa de nó no 3D e um caso governante a mais, o que traciona cada linha de parafusos.
- Pendências: comparar um caso com o CYPE Connect.

Validação: aprovado pelo Eng. Rodrigo no cartão em 26/12/2026, 22h54 UTC.
