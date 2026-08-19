import os
import sys

import matplotlib.pyplot as plt
import networkx as nx

from soka.Knowledge import Knowledge


def build_graph(g):
    """Build a DiGraph, node-id->name map, and edge-id->name map from a soka graph."""
    G = nx.DiGraph()
    nodemap = dict()
    for vid in g.get_vertices():
        name = g.get_vertex(vid)['name']
        nodemap[vid] = name
        G.add_node(vid, label=name)

    edgemap = dict()
    for eid in g.get_arcs():
        arc = g.get_arc(eid)
        start = arc['start']
        end = arc['end']
        name = arc['name']
        edgemap[(start, end)] = name
        G.add_edge(start, end, label=name)

    return G, nodemap, edgemap


def find_node_id(nodemap, name):
    for vid, node_name in nodemap.items():
        if node_name == name:
            return vid
    return None


def get_subgraph(G, node_id, levels, nodemap, edgemap):
    """Induced subgraph reachable from node_id within `levels` hops."""
    tree = nx.bfs_tree(G, source=node_id, depth_limit=levels)

    S = nx.DiGraph()
    sub_nodemap = dict()
    for vid in tree.nodes():
        sub_nodemap[vid] = nodemap[vid]
        S.add_node(vid, label=nodemap[vid])

    sub_edgemap = dict()
    for eid in tree.edges():
        name = edgemap[eid]
        sub_edgemap[eid] = name
        S.add_edge(eid[0], eid[1], label=name)

    return S, sub_nodemap, sub_edgemap


def draw_graph(G, nodemap, edgemap):
    pos = nx.spring_layout(G, seed=11)

    nx.draw_networkx_nodes(G, pos, node_size=20, node_color="lightblue")
    nx.draw_networkx_edges(G, pos, arrowstyle="->", edge_color="gray")
    nx.draw_networkx_labels(G, pos, labels=nodemap, font_size=10, font_color="black",
                             horizontalalignment='left')
    nx.draw_networkx_edge_labels(G, pos, edge_labels=edgemap, font_color='red')

    plt.title("Knowledge Graph Visualization")
    plt.show()


def main():
    print(f'Working in directory {os.getcwd()}.')

    node = '' if len(sys.argv) < 2 else sys.argv[1]
    max_level = 2

    if os.path.isfile('graph.s3db') == False:
        print(f'ERROR: The file \'graph.s3db\' does not exist in the current directory.')
        sys.exit(-1)

    kb = Knowledge('graph')
    G, nodemap, edgemap = build_graph(kb.graph)

    if len(node):
        node_id = find_node_id(nodemap, node)
        if node_id is None:
            print(f'ERROR: Cannot locate a node \'{node}\'.')
            sys.exit(-1)
    else:
        node_id = None

    if node_id is not None:
        G, nodemap, edgemap = get_subgraph(G, node_id, max_level, nodemap, edgemap)

    draw_graph(G, nodemap, edgemap)


if __name__ == '__main__':
    main()
