"""Workload: the OneMax example from DEAP's repository, smaller and without its fixed seed.

A genetic algorithm looks for a list of ones. The program prints the best and
the average fitness of each generation, and the best individual.
"""

import random

from deap import algorithms, base, creator, tools

BITS = 30
PEOPLE = 40
GENERATIONS = 8


def fitness(individual: list[int]) -> tuple[int]:
    return (sum(individual),)


def main() -> None:
    creator.create("FitnessMax", base.Fitness, weights=(1.0,))
    creator.create("Individual", list, fitness=creator.FitnessMax)
    toolbox = base.Toolbox()
    toolbox.register("bit", random.randint, 0, 1)
    toolbox.register("individual", tools.initRepeat, creator.Individual, toolbox.bit, BITS)
    toolbox.register("population", tools.initRepeat, list, toolbox.individual)
    toolbox.register("evaluate", fitness)
    toolbox.register("mate", tools.cxTwoPoint)
    toolbox.register("mutate", tools.mutFlipBit, indpb=0.05)
    toolbox.register("select", tools.selTournament, tournsize=3)

    best = tools.HallOfFame(1)
    stats = tools.Statistics(lambda individual: individual.fitness.values[0])
    stats.register("max", max)
    stats.register("sum", sum)
    population = toolbox.population(n=PEOPLE)
    algorithms.eaSimple(
        population, toolbox, cxpb=0.5, mutpb=0.2, ngen=GENERATIONS, stats=stats, halloffame=best
    )
    print("best", best[0])


if __name__ == "__main__":
    main()
