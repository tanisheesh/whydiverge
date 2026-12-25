"""Workload: two randomised NetworkX algorithms on its graph of characters in Les Miserables.

The nodes are strings. The program prints a maximal independent set and the
communities found by the Louvain method, both sorted.
"""

import networkx as nx


def main() -> None:
    graph = nx.les_miserables_graph()
    print("independent", sorted(nx.maximal_independent_set(graph)))
    communities = nx.community.louvain_communities(graph)
    for members in sorted(sorted(community) for community in communities):
        print("community", members)


if __name__ == "__main__":
    main()
