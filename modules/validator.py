"""Validação independente das regras da escala antes da exportação."""

from __future__ import annotations

from .models import AtribuicaoGreen, AtribuicaoYellow, DomingoEscalado, Escala, Voluntario


def erros_red(voluntario: Voluntario) -> list[str]:
    erros: list[str] = []
    if not voluntario.ativo:
        erros.append(f"RED: {voluntario.nome} está inativo.")
    if voluntario.is_lider:
        erros.append(f"RED: líder não pode ser escalado ({voluntario.nome}).")
    if not voluntario.funcoes.red:
        erros.append(f"RED: {voluntario.nome} não possui habilitação para Red.")
    return erros


def erros_yellow(atribuicao: AtribuicaoYellow) -> list[str]:
    erros: list[str] = []
    responsavel, auxiliar = atribuicao.responsavel, atribuicao.auxiliar

    for voluntario, papel in ((responsavel, "responsável"), (auxiliar, "auxiliar")):
        if not voluntario.ativo:
            erros.append(f"YELLOW: {voluntario.nome} está inativo como {papel}.")
        if voluntario.is_lider:
            erros.append(f"YELLOW: líder não pode ser escalado ({voluntario.nome}).")

    if not responsavel.funcoes.pode_yellow_responsavel():
        erros.append(f"YELLOW: {responsavel.nome} não está habilitado como responsável.")
    if not auxiliar.funcoes.pode_yellow_auxiliar():
        erros.append(f"YELLOW: {auxiliar.nome} não está habilitado como auxiliar.")
    if responsavel.id == auxiliar.id:
        erros.append("YELLOW: responsável e auxiliar não podem ser a mesma pessoa.")

    if (
        responsavel.is_strong
        and auxiliar.is_strong
        and responsavel.genero != auxiliar.genero
    ):
        erros.append(
            "YELLOW: duas pessoas Strong de gêneros opostos não podem servir juntas "
            f"({responsavel.nome} e {auxiliar.nome})."
        )

    return erros


def _porta_pertence_a_composicao(adultos: list[Voluntario], porta: Voluntario) -> bool:
    """Confere se a porta integra uma das composições mínimas autorizadas."""
    altos = [p for p in adultos if p.desempenho_alto]
    baixos = [p for p in adultos if p.desempenho_baixo]

    opcao_a = porta.desempenho_alto and len(altos) >= 2
    opcao_b = len(altos) >= 1 and len(baixos) >= 2
    return opcao_a or opcao_b


def erros_green(green: AtribuicaoGreen, numero_domingo: int) -> list[str]:
    erros: list[str] = []
    pessoas = green.todos()

    for voluntario in pessoas:
        if not voluntario.ativo:
            erros.append(f"GREEN: {voluntario.nome} está inativo.")
        if voluntario.is_lider:
            erros.append(f"GREEN: líder não pode ser escalado ({voluntario.nome}).")
        if not voluntario.funcoes.green:
            erros.append(f"GREEN: {voluntario.nome} não possui habilitação para Green.")

    total = len(pessoas)
    minimo = 6 if numero_domingo == 2 else 5
    if total < minimo:
        erros.append(
            f"GREEN: o {numero_domingo}º domingo exige no mínimo {minimo} pessoas; foram escaladas {total}."
        )

    if len(green.brinquedao) != 2:
        erros.append(
            f"GREEN: brinquedão precisa ter exatamente 2 voluntários; foram escalados {len(green.brinquedao)}."
        )
    elif not any(p.genero == "male" for p in green.brinquedao):
        erros.append("GREEN: pelo menos um homem deve ficar no brinquedão.")

    adultos = [p for p in pessoas if p.is_adulto]
    altos = [p for p in adultos if p.desempenho_alto]
    baixos = [p for p in adultos if p.desempenho_baixo]
    opcao_a = len(altos) >= 2
    opcao_b = len(adultos) >= 3 and len(altos) >= 1 and len(baixos) >= 2

    if not (opcao_a or opcao_b):
        erros.append(
            "GREEN: composição de adultos insuficiente. Exige 2 adultos High ou "
            "3 adultos (1 High e 2 Low)."
        )

    if not green.porta.is_adulto:
        erros.append("GREEN: a função Piscina/Porta deve ser ocupada por um adulto.")
    elif not _porta_pertence_a_composicao(adultos, green.porta):
        erros.append(
            "GREEN: o adulto da Piscina/Porta precisa fazer parte da composição mínima "
            "(2 High ou 1 High + 2 Low)."
        )

    ids = [p.id for p in pessoas]
    if len(ids) != len(set(ids)):
        erros.append("GREEN: uma pessoa ocupa mais de uma função dentro do Green.")

    if numero_domingo == 2 and not green.apoio:
        erros.append("GREEN: no segundo domingo deve existir ao menos uma pessoa em Apoio.")

    return erros


def _validar_complementares(dom: DomingoEscalado, prefixo: str) -> list[str]:
    erros: list[str] = []
    equipe_ids = {p.id for p in dom.equipe_salinhas()}

    if dom.recepcao.id not in equipe_ids:
        erros.append(f"{prefixo} Recepção precisa ser ocupada por alguém das salinhas.")
    if not dom.recepcao.funcoes.recepcao:
        erros.append(f"{prefixo} {dom.recepcao.nome} não possui habilitação para Recepção.")

    if len(dom.plaquinha) != 2:
        erros.append(f"{prefixo} Plaquinha precisa ter 2 voluntários; foram atribuídos {len(dom.plaquinha)}.")

    ids_plaquinha = [p.id for p in dom.plaquinha]
    if len(ids_plaquinha) != len(set(ids_plaquinha)):
        erros.append(f"{prefixo} Plaquinha possui voluntário repetido.")
    if dom.recepcao.id in ids_plaquinha:
        erros.append(f"{prefixo} Recepção e Plaquinha devem ter pessoas diferentes.")

    for voluntario in dom.plaquinha:
        if voluntario.id not in equipe_ids:
            erros.append(f"{prefixo} {voluntario.nome} não está escalado nas salinhas para fazer Plaquinha.")
        if not voluntario.funcoes.plaquinha:
            erros.append(f"{prefixo} {voluntario.nome} não possui habilitação para Plaquinha.")

    return erros


def validar_escala(
    escala: Escala,
    indisponibilidades: dict[int, set[int]],
    ids_bloqueados_primeiro_domingo: set[int],
) -> list[str]:
    """Retorna todos os erros encontrados; lista vazia significa escala válida."""
    erros: list[str] = []
    contagem_mes: dict[int, tuple[int, str]] = {}
    datas_vistas: set[str] = set()

    for dom in escala.domingos:
        prefixo = f"[{dom.numero_domingo}º domingo - {dom.data.strftime('%d/%m/%Y')}]"

        if dom.data.weekday() != 6:
            erros.append(f"{prefixo} a data informada não é um domingo.")
        if dom.data.isoformat() in datas_vistas:
            erros.append(f"{prefixo} domingo duplicado na escala.")
        datas_vistas.add(dom.data.isoformat())
        if dom.cultos < 1:
            erros.append(f"{prefixo} a quantidade de cultos precisa ser pelo menos 1.")

        erros.extend(f"{prefixo} {e}" for e in erros_red(dom.red))
        erros.extend(f"{prefixo} {e}" for e in erros_yellow(dom.yellow))
        erros.extend(f"{prefixo} {e}" for e in erros_green(dom.green, dom.numero_domingo))
        erros.extend(_validar_complementares(dom, prefixo))

        equipe = dom.equipe_salinhas()
        ids_dia = [p.id for p in equipe]
        if len(ids_dia) != len(set(ids_dia)):
            erros.append(f"{prefixo} uma pessoa foi escalada em mais de um setor das salinhas.")

        indisponiveis = indisponibilidades.get(dom.numero_domingo, set())
        for voluntario in equipe:
            if voluntario.id in indisponiveis:
                erros.append(f"{prefixo} {voluntario.nome} foi escalado apesar de estar indisponível.")

            if dom.numero_domingo == 1 and voluntario.id in ids_bloqueados_primeiro_domingo:
                erros.append(
                    f"{prefixo} {voluntario.nome} serviu no primeiro/último domingo do mês anterior "
                    "e precisa descansar neste primeiro domingo."
                )

            if voluntario.id in contagem_mes:
                quantidade, nome = contagem_mes[voluntario.id]
                contagem_mes[voluntario.id] = (quantidade + 1, nome)
            else:
                contagem_mes[voluntario.id] = (1, voluntario.nome)

    for voluntario_id, (quantidade, nome) in contagem_mes.items():
        if quantidade > 1:
            erros.append(
                f"REPETIÇÃO NO MÊS: {nome} (ID {voluntario_id}) aparece em {quantidade} domingos."
            )

    return erros
