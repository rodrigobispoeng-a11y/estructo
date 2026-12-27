## 26/12/2026 — AS.10b: escada helicoidal

- Macro «Escada helicoidal» (`estructo/modelo/macros_helicoidal.py`): poste central, degraus de chapa sobre nervuras, chegada, guarda-corpo e placa do pé (D-3714).
- Verificação (`estructo/aco/helicoidal.py`): pórtico espacial só dela, com a sobrecarga em todos os degraus e só nos de um lado, os 2,5 kN na ponta do degrau e a
  força no corrimão (D-3715 e D-3716). Relatório «Perfis de aço»: grupo «Escadas helicoidais».
- Fora do pórtico do edifício, com o peso e as forças do pé e da chegada em aviso (D-3717).
- Comando `metalica.escada_helicoidal` no grupo «Aço» e na vista de trabalho. Capturas: `tools/bench/capturar_as10b.py`.

Pendência: AS.10d (ligação da chegada e forças da escada nos dois pisos).

- Revisão independente, 1ª rodada: reprovado. Entraram a punção da parede do poste e do montante, a conta das duas nervuras juntas, a recusa do primeiro degrau
  encostado na placa do pé e a do degrau de cima no corrimão. O poste de partida passou a TC 141,30 × 6,30.
- 2ª rodada: reprovado pelo momento resistente do par de nervuras, alto demais (faltava o divisor 1 + 0,25·η da linha dos perfis I), e pela punção do par, que faltava. O
  valor de conferência do teste repetia o erro e foi refeito pela fórmula.
- `test_faixa_botoes_r13`: a largura fixa de 4.000 já não cabia todos os botões; passou a ser a soma das larguras.
- 3ª rodada: a correção do par foi aceita; reprovado por dois coeficientes. O «Além do peso próprio» passou de 1,25 para 1,50, como na escada reta, e cada caso roda também
  com o peso a 1,0, que governa os chumbadores. Os dois têm teste.

Ok visual do Eng. Rodrigo em 26/12/2026; item marcado no roadmap.
- Conferência das fórmulas da parede do poste (EN 1993-1-8, 7.4.2): iguais às do guia da Tata Steel, mas sem exemplo resolvido publicado com momento ou punção. A parede do
  poste e a do montante não dizem mais «atende»: reprovam, ou saem como não verificadas, com o número no aviso (D-3716).
- 4ª revisão, só das últimas correções: aprovado. O aviso da parede agora diz quando outra conta dela reprova, e o alívio do peso nos chumbadores ganhou conta à mão.
