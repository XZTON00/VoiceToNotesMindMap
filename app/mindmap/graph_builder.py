from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

import networkx as nx

from .keyword_extractor import extract_keywords_per_paragraph, pick_main_topic
from .text_processor import split_paragraphs

COLOR_ROOT = "#FF6B6B"
COLOR_TOPIC = "#4ECDC4"
COLOR_KEYWORD = "#6C63FF"

NODE_TYPE_ROOT = "root"
NODE_TYPE_TOPIC = "topic"
NODE_TYPE_SUBTOPIC = "subtopic"


@dataclass
class BuiltNode:
    temp_id: int
    label: str
    node_type: str
    parent_temp_id: Optional[int]
    pos_x: float
    pos_y: float
    color: str


@dataclass
class BuiltConnection:
    source_temp_id: int
    target_temp_id: int
    relationship_label: str = ""


@dataclass
class MindMapGraph:
    nodes: list[BuiltNode] = field(default_factory=list)
    connections: list[BuiltConnection] = field(default_factory=list)
    graph: nx.DiGraph = field(default_factory=nx.DiGraph)


def build_mind_map(transcript_text: str, language: str = "en-us") -> MindMapGraph:
    """paragraphs -> keywords -> main topic -> topic nodes -> keyword leaves -> edges."""
    paragraphs = split_paragraphs(transcript_text)
    result = MindMapGraph()
    if not paragraphs:
        return result

    root_label = pick_main_topic(paragraphs, language=language)
    per_paragraph = extract_keywords_per_paragraph(paragraphs, language=language)

    next_id = 1
    root_id = next_id
    next_id += 1
    result.nodes.append(BuiltNode(root_id, root_label, NODE_TYPE_ROOT, None, 0.0, 0.0, COLOR_ROOT))
    result.graph.add_node(root_id, label=root_label, kind=NODE_TYPE_ROOT)

    topic_radius, keyword_radius = 320.0, 150.0
    for idx, (paragraph, keywords) in enumerate(zip(paragraphs, per_paragraph)):
        angle = (2 * math.pi * idx) / len(paragraphs)
        topic_id = next_id
        next_id += 1
        label = keywords[0].word.capitalize() if keywords else " ".join(paragraph.split()[:3]) or "Topic"
        tx, ty = topic_radius * math.cos(angle), topic_radius * math.sin(angle)
        result.nodes.append(BuiltNode(topic_id, label, NODE_TYPE_TOPIC, root_id, tx, ty, COLOR_TOPIC))
        result.graph.add_node(topic_id, label=label, kind=NODE_TYPE_TOPIC)
        result.graph.add_edge(root_id, topic_id, label="covers")
        result.connections.append(BuiltConnection(root_id, topic_id, "covers"))

        # The topic label already uses the top keyword, so leaves use the rest.
        leaves = keywords[1:] if len(keywords) > 1 else []
        for k_idx, keyword in enumerate(leaves):
            k_angle = angle + (k_idx - (len(leaves) - 1) / 2) * 0.55
            kid = next_id
            next_id += 1
            result.nodes.append(BuiltNode(kid, keyword.word, NODE_TYPE_SUBTOPIC, topic_id,
                                          tx + keyword_radius * math.cos(k_angle),
                                          ty + keyword_radius * math.sin(k_angle), COLOR_KEYWORD))
            result.graph.add_node(kid, label=keyword.word, kind=NODE_TYPE_SUBTOPIC, weight=keyword.weight)
            result.graph.add_edge(topic_id, kid, label="relates to")
            result.connections.append(BuiltConnection(topic_id, kid, "relates to"))
    return result


def to_repository_payload(mind_map: MindMapGraph):
    nodes = [{"temp_id": n.temp_id, "label": n.label, "node_type": n.node_type,
              "parent_temp_id": n.parent_temp_id, "pos_x": n.pos_x, "pos_y": n.pos_y, "color": n.color}
             for n in mind_map.nodes]
    conns = [(c.source_temp_id, c.target_temp_id, c.relationship_label) for c in mind_map.connections]
    return nodes, conns
