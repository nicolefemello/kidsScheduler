"""Geração mensal por backtracking, respeitando Red -> Yellow -> Green.

Nenhum líder é considerado. Nenhum voluntário aparece em mais de um domingo
no mesmo mês. Recepção e Plaquinha são funções complementares de pessoas que
já integram a equipe das salinhas.
"""

from __future__ import annotations

import itertools
import random
from calendar import Calendar
from dataclasses import replace
from datetime import date
from typing import Iterator

from .models import (
    AtribuicaoGreen,
    AtribuicaoYellow,
    DomingoEscalado,
    Escala,
    Voluntario,
)
from .validator import erros_green


class EscalaImpossivelError(Exception):
    """Não foi possível encontrar uma escala que respeite as regras obrigatórias."""


def domingos_do_mes(ano: int, mes: int) -> list[tuple[int, date]]:
    """Retorna (posição do domingo no calendário, data), em ordem cronológica."""
    calendario = Calendar(firstweekday=0)
    resultado: list[tuple[int, date]] = []
    posicao = 0
    for semana in calendario.monthdayscalendar(ano, mes):
        dia = semana[6]
        if dia:
            posicao += 1
            resultado.append((posicao, date(ano, mes, dia)))
    return resultado


def _embaralhar_priorizando(
    candidatos: list[Voluntario], rng: random.Random, perfil
) -> list[Voluntario]:
    grupos: dict[int, list[Voluntario]] = {}
    for voluntario in candidatos:
        grupos.setdefault(perfil(voluntario), []).append(voluntario)
    resultado: list[Voluntario] = []
    for chave in sorted(grupos):
        grupo = grupos[chave]
        rng.shuffle(grupo)
        resultado.extend(grupo)
    return resultado


def _elegiveis(
    voluntarios: list[Voluntario],
    numero_domingo: int,
    indisponibilidades: dict[int, set[int]],
    ids_bloqueados_primeiro_domingo: set[int],
    usados: set[int],
    habilitado,
) -> list[Voluntario]:
    indisponiveis = indisponibilidades.get(numero_domingo, set())
    return [
        v
        for v in voluntarios
        if v.ativo
        and not v.is_lider
        and habilitado(v)
        and v.id not in indisponiveis
        and v.id not in usados
        and not (numero_domingo == 1 and v.id in ids_bloqueados_primeiro_domingo)
    ]


def _perfil_red(v: Voluntario) -> int:
    # Prioriza quem tem menos alternativas e, em empate, preserva adultos
    # para a composição obrigatória do Green.
    if not v.funcoes.green and not v.funcoes.pode_yellow_responsavel():
        return 0
    if v.funcoes.green and not v.funcoes.pode_yellow_responsavel():
        return 1 if v.is_strong else 2
    return 3 if v.is_strong else 4


def _perfil_yellow_responsavel(v: Voluntario) -> int:
    # Strong pode ocupar Yellow, enquanto adultos são escassos no Green.
    exclusivo = v.funcoes.yellow == "responsavel"
    return (0 if exclusivo else 1) if v.is_strong else (2 if exclusivo else 3)


def _perfil_yellow_auxiliar(v: Voluntario) -> int:
    exclusivo = v.funcoes.yellow == "auxiliar"
    return (0 if exclusivo else 1) if v.is_strong else (2 if exclusivo else 3)


def _opcoes_yellow(
    voluntarios: list[Voluntario],
    numero_domingo: int,
    indisponibilidades: dict[int, set[int]],
    bloqueados: set[int],
    usados: set[int],
    rng: random.Random,
) -> list[AtribuicaoYellow]:
    responsaveis = _embaralhar_priorizando(
        _elegiveis(
            voluntarios, numero_domingo, indisponibilidades, bloqueados,
            usados, lambda v: v.funcoes.pode_yellow_responsavel(),
        ),
        rng,
        _perfil_yellow_responsavel,
    )

    pares: list[tuple[int, int, AtribuicaoYellow]] = []
    ordem = 0
    for responsavel in responsaveis:
        auxiliares = _embaralhar_priorizando(
            _elegiveis(
                voluntarios, numero_domingo, indisponibilidades, bloqueados,
                usados | {responsavel.id}, lambda v: v.funcoes.pode_yellow_auxiliar(),
            ),
            rng,
            _perfil_yellow_auxiliar,
        )
        for auxiliar in auxiliares:
            if responsavel.id == auxiliar.id:
                continue
            if (
                responsavel.is_strong
                and auxiliar.is_strong
                and responsavel.genero != auxiliar.genero
            ):
                continue
            perfil = _perfil_yellow_responsavel(responsavel) + _perfil_yellow_auxiliar(auxiliar)
            pares.append((perfil, ordem, AtribuicaoYellow(responsavel, auxiliar)))
            ordem += 1

    # O perfil funcional vem antes da ordem sorteada; empates continuam aleatórios.
    rng.shuffle(pares)
    pares.sort(key=lambda item: item[0])
    return [item[2] for item in pares]


def _composicoes_adultos_com_porta(
    porta: Voluntario, adultos_disponiveis: list[Voluntario]
) -> list[tuple[Voluntario, ...]]:
    """Gera composições adultas que incluem a pessoa escolhida para a porta."""
    outros = [v for v in adultos_disponiveis if v.id != porta.id]
    altos = [v for v in outros if v.desempenho_alto]
    baixos = [v for v in outros if v.desempenho_baixo]
    composicoes: list[tuple[Voluntario, ...]] = []

    if porta.desempenho_alto:
        # Opção A: a porta + outro adulto High.
        for alto in altos:
            composicoes.append((porta, alto))
        # Opção B: a porta High + dois adultos Low.
        for dupla in itertools.combinations(baixos, 2):
            composicoes.append((porta, *dupla))
    else:
        # Opção B: a porta Low + um adulto High + outro adulto Low.
        for alto in altos:
            for baixo in baixos:
                if alto.id != baixo.id:
                    composicoes.append((porta, alto, baixo))

    return composicoes


def _opcoes_green(
    voluntarios: list[Voluntario],
    numero_domingo: int,
    red: Voluntario,
    yellow: AtribuicaoYellow,
    indisponibilidades: dict[int, set[int]],
    bloqueados: set[int],
    usados: set[int],
    rng: random.Random,
    limite_opcoes: int = 2500,
) -> Iterator[AtribuicaoGreen]:
    """Enumera equipes Green válidas, sorteando a ordem das alternativas."""
    pool = _elegiveis(
        voluntarios, numero_domingo, indisponibilidades, bloqueados, usados,
        lambda v: v.funcoes.green,
    )
    minimo = 6 if numero_domingo == 2 else 5
    if len(pool) < minimo:
        return

    adultos = [v for v in pool if v.is_adulto]
    portas = adultos[:]
    rng.shuffle(portas)
    # Adultos High têm preferência para a porta, mas Low ainda pode atender à opção B.
    portas.sort(key=lambda v: (not v.desempenho_alto, rng.random()))

    opcoes_emitidas = 0
    assinaturas: set[tuple[int, ...]] = set()

    for porta in portas:
        composicoes = _composicoes_adultos_com_porta(porta, adultos)
        rng.shuffle(composicoes)

        for composicao in composicoes:
            ids_composicao = {v.id for v in composicao}
            obrigatorios = [v for v in composicao if v.id != porta.id]
            opcionais = [v for v in pool if v.id not in ids_composicao]
            # Preenche as outras posições primeiro com Strong, preservando adultos
            # para que todos os domingos consigam cumprir a composição mínima.
            grupos_opcionais = [
                [v for v in opcionais if v.is_strong and v.genero == "male"],
                [v for v in opcionais if v.is_strong and v.genero != "male"],
                [v for v in opcionais if v.is_adulto and v.genero == "male"],
                [v for v in opcionais if v.is_adulto and v.genero != "male"],
            ]
            opcionais = []
            for grupo in grupos_opcionais:
                rng.shuffle(grupo)
                opcionais.extend(grupo)
            quantidade_opcionais = 4 - len(obrigatorios)
            if quantidade_opcionais < 0:
                continue

            for extras in itertools.combinations(opcionais, quantidade_opcionais):
                quatro = [*obrigatorios, *extras]
                if len(quatro) != 4:
                    continue

                pares_brinquedao = [
                    par for par in itertools.combinations(quatro, 2)
                    if any(p.genero == "male" for p in par)
                ]
                rng.shuffle(pares_brinquedao)

                for dupla_brinquedao in pares_brinquedao:
                    ids_brinquedao = {p.id for p in dupla_brinquedao}
                    restantes = [p for p in quatro if p.id not in ids_brinquedao]
                    rng.shuffle(restantes)

                    green = AtribuicaoGreen(
                        porta=porta,
                        brinquedos_casinhas=restantes[0],
                        escorregadores=restantes[1],
                        brinquedao=list(dupla_brinquedao),
                        apoio=[],
                    )

                    if numero_domingo == 2:
                        base_ids = {p.id for p in green.todos()}
                        apoios = [p for p in pool if p.id not in base_ids]
                        rng.shuffle(apoios)
                        # Preferência por meninos no apoio do segundo domingo.
                        apoios.sort(key=lambda p: (p.genero != "male", rng.random()))
                        for apoio in apoios:
                            opcao = replace(green, apoio=[apoio])
                            if erros_green(opcao, numero_domingo):
                                continue
                            assinatura = tuple(sorted(p.id for p in opcao.todos()))
                            if assinatura in assinaturas:
                                continue
                            assinaturas.add(assinatura)
                            yield opcao
                            opcoes_emitidas += 1
                            if opcoes_emitidas >= limite_opcoes:
                                return
                    else:
                        if erros_green(green, numero_domingo):
                            continue
                        assinatura = tuple(sorted(p.id for p in green.todos()))
                        if assinatura in assinaturas:
                            continue
                        assinaturas.add(assinatura)
                        yield green
                        opcoes_emitidas += 1
                        if opcoes_emitidas >= limite_opcoes:
                            return


def _candidatos_green_externo(
    voluntarios: list[Voluntario],
    numero_domingo: int,
    indisponibilidades: dict[int, set[int]],
    bloqueados: set[int],
    usados: set[int],
    habilidade,
) -> list[Voluntario]:
    return _elegiveis(
        voluntarios, numero_domingo, indisponibilidades, bloqueados, usados,
        lambda v: v.funcoes.green and habilidade(v),
    )


def _finalizar_complementares(
    domingos: list[tuple[int, date]],
    voluntarios: list[Voluntario],
    reds: dict[int, Voluntario],
    yellows: dict[int, AtribuicaoYellow],
    greens: dict[int, AtribuicaoGreen],
    indisponibilidades: dict[int, set[int]],
    bloqueados: set[int],
    usados_core: set[int],
    rng: random.Random,
) -> dict[int, tuple[Voluntario, list[Voluntario]]] | None:
    """Atribui Recepção/Plaquinha e apoios extras sem repetir ninguém no mês."""
    usados = set(usados_core)
    resultado: dict[int, tuple[Voluntario, list[Voluntario]]] = {}

    # Faz primeiro os domingos mais restritos: o segundo exige mais Green.
    ordem = sorted(domingos, key=lambda item: (item[0] != 2, item[0]))

    def backtrack_complementares(indice: int) -> bool:
        if indice == len(ordem):
            return True

        numero_domingo, _ = ordem[indice]
        green = greens[numero_domingo]

        def equipe_atual() -> list[Voluntario]:
            return [reds[numero_domingo], *yellows[numero_domingo].todos(), *green.todos()]

        equipe = equipe_atual()
        ids_equipe = {v.id for v in equipe}

        recepcao_existentes = [v for v in equipe if v.funcoes.recepcao]
        recepcao_externos = _candidatos_green_externo(
            voluntarios, numero_domingo, indisponibilidades, bloqueados, usados,
            lambda v: v.funcoes.recepcao,
        )
        rng.shuffle(recepcao_existentes)
        rng.shuffle(recepcao_externos)
        opcoes_recepcao = recepcao_existentes + recepcao_externos

        for recepcao in opcoes_recepcao:
            adicionados_recepcao: list[Voluntario] = []
            if recepcao.id not in ids_equipe:
                green.apoio.append(recepcao)
                usados.add(recepcao.id)
                adicionados_recepcao.append(recepcao)

            equipe_com_recepcao = equipe_atual()
            ids_com_recepcao = {v.id for v in equipe_com_recepcao}
            plaquinha_existentes = [
                v for v in equipe_com_recepcao
                if v.funcoes.plaquinha and v.id != recepcao.id
            ]
            plaquinha_externos = _candidatos_green_externo(
                voluntarios, numero_domingo, indisponibilidades, bloqueados, usados,
                lambda v: v.funcoes.plaquinha,
            )
            rng.shuffle(plaquinha_existentes)
            rng.shuffle(plaquinha_externos)
            opcoes_plaquinha = plaquinha_existentes + plaquinha_externos

            for dupla in itertools.combinations(opcoes_plaquinha, 2):
                ids_dupla = {v.id for v in dupla}
                if len(ids_dupla) != 2 or recepcao.id in ids_dupla:
                    continue
                if any(not v.funcoes.plaquinha for v in dupla):
                    continue

                adicionados_plaquinha: list[Voluntario] = []
                valido = True
                for voluntario in dupla:
                    if voluntario.id not in ids_com_recepcao:
                        # O candidato precisa continuar livre no mês e elegível neste domingo.
                        if voluntario.id in usados:
                            valido = False
                            break
                        green.apoio.append(voluntario)
                        usados.add(voluntario.id)
                        adicionados_plaquinha.append(voluntario)

                if valido:
                    resultado[numero_domingo] = (recepcao, list(dupla))
                    if backtrack_complementares(indice + 1):
                        return True
                    resultado.pop(numero_domingo, None)

                for voluntario in reversed(adicionados_plaquinha):
                    green.apoio.remove(voluntario)
                    usados.discard(voluntario.id)

            for voluntario in reversed(adicionados_recepcao):
                green.apoio.remove(voluntario)
                usados.discard(voluntario.id)

        return False

    if not backtrack_complementares(0):
        return None

    # Todos os apoios necessários às funções complementares já foram reservados.
    # Distribui os demais voluntários Green disponíveis de modo equilibrado.
    extras = [
        v for v in voluntarios
        if v.ativo and not v.is_lider and v.funcoes.green and v.id not in usados
    ]
    rng.shuffle(extras)
    # Prioriza meninos para as vagas extras de apoio, sem tornar isso obrigatório.
    extras.sort(key=lambda v: (v.genero != "male", rng.random()))

    for voluntario in extras:
        domingos_possiveis = [
            pos for pos, _ in domingos
            if voluntario.id not in indisponibilidades.get(pos, set())
            and not (pos == 1 and voluntario.id in bloqueados)
        ]
        if not domingos_possiveis:
            continue

        menor_quantidade = min(len(greens[pos].apoio) for pos in domingos_possiveis)
        empatados = [
            pos for pos in domingos_possiveis
            if len(greens[pos].apoio) == menor_quantidade
        ]
        # Em caso de empate, um menino tem preferência pelo segundo domingo.
        if voluntario.genero == "male" and 2 in empatados:
            destino = 2
        else:
            destino = rng.choice(empatados)

        greens[destino].apoio.append(voluntario)
        usados.add(voluntario.id)

    return resultado


def _green_futuro_viavel(
    futuros: list[tuple[int, date]],
    voluntarios: list[Voluntario],
    indisponibilidades: dict[int, set[int]],
    bloqueados: set[int],
    usados: set[int],
) -> bool:
    """Testes necessários de capacidade para podar ramos inviáveis cedo."""
    if not futuros:
        return True

    uniao: dict[int, Voluntario] = {}
    for numero_domingo, _ in futuros:
        candidatos = _elegiveis(
            voluntarios, numero_domingo, indisponibilidades, bloqueados,
            usados, lambda v: v.funcoes.green,
        )
        minimo = 6 if numero_domingo == 2 else 5
        if len(candidatos) < minimo:
            return False
        if not any(v.genero == "male" for v in candidatos):
            return False
        uniao.update({v.id: v for v in candidatos})

    adultos = [v for v in uniao.values() if v.is_adulto]
    altos = sum(v.desempenho_alto for v in adultos)
    baixos = sum(v.desempenho_baixo for v in adultos)
    quantidade_domingos = len(futuros)

    # Para cada domingo: Opção A usa 2 High; Opção B usa 1 High + 2 Low.
    # Se b domingos usarem a Opção B, são necessários 2*n-b High e 2*b Low.
    composicao_possivel = any(
        altos >= (2 * quantidade_domingos - b) and baixos >= (2 * b)
        for b in range(quantidade_domingos + 1)
    )
    if not composicao_possivel:
        return False

    # Uma mesma pessoa não pode cobrir o brinquedão em dois domingos.
    homens_unicos = {v.id for v in uniao.values() if v.genero == "male"}
    if len(homens_unicos) < quantidade_domingos:
        return False

    return True


def gerar_escala_mes(
    ano: int,
    mes: int,
    domingos: list[tuple[int, date]],
    cultos_por_domingo: dict[int, int],
    voluntarios: list[Voluntario],
    indisponibilidades: dict[int, set[int]],
    ids_bloqueados_primeiro_domingo: set[int],
    seed: int | None = None,
    limite_opcoes_green: int = 2500,
) -> Escala:
    """Encontra uma escala mensal válida por backtracking global entre setores."""
    if not domingos:
        raise EscalaImpossivelError("Não há domingos com Espaço Kids neste mês.")

    rng = random.Random(seed)
    elegiveis = [v for v in voluntarios if v.ativo and not v.is_lider]
    if not elegiveis:
        raise EscalaImpossivelError("Não existem voluntários ativos que não sejam líderes.")

    reds: dict[int, Voluntario] = {}
    yellows: dict[int, AtribuicaoYellow] = {}
    greens: dict[int, AtribuicaoGreen] = {}
    usados: set[int] = set()
    complementares_final: dict[int, tuple[Voluntario, list[Voluntario]]] | None = None

    def backtrack_green(indice: int, ordem: list[tuple[int, date]]) -> bool:
        nonlocal complementares_final
        if indice == len(ordem):
            # Faz cópias das atribuições para que uma tentativa recusada não contamine outra.
            greens_copia = {
                pos: AtribuicaoGreen(
                    porta=g.porta,
                    brinquedos_casinhas=g.brinquedos_casinhas,
                    escorregadores=g.escorregadores,
                    brinquedao=list(g.brinquedao),
                    apoio=list(g.apoio),
                )
                for pos, g in greens.items()
            }
            final = _finalizar_complementares(
                domingos, elegiveis, reds, yellows, greens_copia,
                indisponibilidades, ids_bloqueados_primeiro_domingo,
                usados, rng,
            )
            if final is None:
                return False
            greens.clear()
            greens.update(greens_copia)
            complementares_final = final
            return True

        numero_domingo, _ = ordem[indice]
        opcoes = _opcoes_green(
            elegiveis,
            numero_domingo,
            reds[numero_domingo],
            yellows[numero_domingo],
            indisponibilidades,
            ids_bloqueados_primeiro_domingo,
            usados,
            rng,
            limite_opcoes=limite_opcoes_green,
        )

        for green in opcoes:
            ids = {v.id for v in green.todos()}
            if len(ids) != len(green.todos()) or ids & usados:
                continue
            greens[numero_domingo] = green
            usados.update(ids)

            futuros = ordem[indice + 1:]
            futuro_viavel = _green_futuro_viavel(
                futuros, elegiveis, indisponibilidades,
                ids_bloqueados_primeiro_domingo, usados,
            )
            if futuro_viavel and backtrack_green(indice + 1, ordem):
                return True

            for voluntario_id in ids:
                usados.discard(voluntario_id)
            greens.pop(numero_domingo, None)

        return False

    def backtrack_yellow(indice: int) -> bool:
        if indice == len(domingos):
            # O segundo domingo é o mais restrito no Green; tenta-o primeiro.
            ordem_green = sorted(domingos, key=lambda item: (item[0] != 2, item[0]))
            if not _green_futuro_viavel(
                ordem_green, elegiveis, indisponibilidades,
                ids_bloqueados_primeiro_domingo, usados,
            ):
                return False
            return backtrack_green(0, ordem_green)

        numero_domingo, _ = domingos[indice]
        opcoes = _opcoes_yellow(
            elegiveis,
            numero_domingo,
            indisponibilidades,
            ids_bloqueados_primeiro_domingo,
            usados,
            rng,
        )

        for yellow in opcoes:
            ids = {yellow.responsavel.id, yellow.auxiliar.id}
            if len(ids) != 2 or ids & usados:
                continue
            yellows[numero_domingo] = yellow
            usados.update(ids)

            if backtrack_yellow(indice + 1):
                return True

            usados.difference_update(ids)
            yellows.pop(numero_domingo, None)

        return False

    def backtrack_red(indice: int) -> bool:
        if indice == len(domingos):
            return backtrack_yellow(0)

        numero_domingo, _ = domingos[indice]
        candidatos = _elegiveis(
            elegiveis,
            numero_domingo,
            indisponibilidades,
            ids_bloqueados_primeiro_domingo,
            usados,
            lambda v: v.funcoes.red,
        )
        candidatos = _embaralhar_priorizando(candidatos, rng, _perfil_red)

        for voluntario in candidatos:
            reds[numero_domingo] = voluntario
            usados.add(voluntario.id)

            if backtrack_red(indice + 1):
                return True

            usados.discard(voluntario.id)
            reds.pop(numero_domingo, None)

        return False

    if not backtrack_red(0) or complementares_final is None:
        resumo = _resumo_insuficiencia(domingos, elegiveis, indisponibilidades)
        raise EscalaImpossivelError(
            "Não foi possível encontrar uma escala completa sem repetir voluntários. "
            "Nenhum arquivo foi gerado.\n\n"
            f"Diagnóstico preliminar:\n{resumo}\n\n"
            "Verifique especialmente as habilitações de Red/Yellow/Green, a composição "
            "de adultos High/Low, homens disponíveis para o brinquedão e pessoas "
            "habilitadas para Recepção e Plaquinha."
        )

    domingos_montados: list[DomingoEscalado] = []
    for numero_domingo, data_domingo in domingos:
        recepcao, plaquinha = complementares_final[numero_domingo]
        domingos_montados.append(
            DomingoEscalado(
                data=data_domingo,
                numero_domingo=numero_domingo,
                cultos=cultos_por_domingo[numero_domingo],
                red=reds[numero_domingo],
                yellow=yellows[numero_domingo],
                green=greens[numero_domingo],
                recepcao=recepcao,
                plaquinha=plaquinha,
            )
        )

    return Escala(ano=ano, mes=mes, domingos=domingos_montados)


def _resumo_insuficiencia(
    domingos: list[tuple[int, date]],
    voluntarios: list[Voluntario],
    indisponibilidades: dict[int, set[int]],
) -> str:
    linhas: list[str] = []
    for numero_domingo, data_domingo in domingos:
        indisponiveis = indisponibilidades.get(numero_domingo, set())
        disponiveis = [v for v in voluntarios if v.id not in indisponiveis]
        red = sum(v.funcoes.red for v in disponiveis)
        resp = sum(v.funcoes.pode_yellow_responsavel() for v in disponiveis)
        aux = sum(v.funcoes.pode_yellow_auxiliar() for v in disponiveis)
        green = sum(v.funcoes.green for v in disponiveis)
        adultos_high = sum(v.funcoes.green and v.is_adulto and v.desempenho_alto for v in disponiveis)
        homens_green = sum(v.funcoes.green and v.genero == "male" for v in disponiveis)
        recepcao = sum(v.funcoes.recepcao for v in disponiveis)
        plaquinha = sum(v.funcoes.plaquinha for v in disponiveis)
        linhas.append(
            f"{numero_domingo}º domingo ({data_domingo:%d/%m}): Red={red}, Yellow responsável={resp}, "
            f"Yellow auxiliar={aux}, Green={green}, adultos High habilitados no Green={adultos_high}, "
            f"homens habilitados no Green={homens_green}, Recepção={recepcao}, Plaquinha={plaquinha}."
        )
    return "\n".join(linhas)
