==Objective ==
* Extract the text of Frankenstein to lingua primae

==Input files==
* $SOURCE_TEXT: frankenstein.txt (attached)
* $REFERENCE_DOCUMENT: Living_Knowledge___Springer___Journal.pdf  (attached)
* $SCHEMATIC_DIAGRAM: Language-Symbols.png (attached)

==What is Lingua Primae==

The attached research document discusses a knowledge encoding scheme that translates a given truth-apt proposition into one of 7 primitive language constructs. Study the document $REFERENCE_DOCUMENT for details.


==Instructions==
* Extract each sentence in the text $SOURCE_TEXT. 
* Assign each sentence an ID.
* For each statement extract as many Lingua Primae primitives that can be used to represent extracted from the sentence.
* Aggregate each primitive into a collection associated with the sentence ID.
* The primitives are the be represented as metagraphs where the type of the arc is as stated in the diagram $SCHEMATIC_DIAGRAM. Develop an type enumeration for each arc.
* Write the output into a directory of file

==Format of Output==

The format of the output is a tabular CSV file that can be imported into a metagraph database.

The database has the following schema

Vertices:
[vertices] (
[id] INTEGER  PRIMARY KEY AUTOINCREMENT NULL,
[guid] VARCHAR(64)  NULL,
[name] VARCHAR(64)  NULL,
[type] INTEGER  NULL,
[value] REAL  NULL
)

Arcs:
[arcs] (
[id] INTEGER  PRIMARY KEY AUTOINCREMENT NULL,
[graph_id] INTEGER  NULL,
[name] VARCHAR(64)  NULL,
[type] INTEGER  NULL,
[guid] VARCHAR(64)  NULL,
[start] INTEGER  NULL,
[end] INTEGER  NULL,
[weight] REAL  NULL,
[anchor] INTEGER  NULL
)
