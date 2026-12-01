Using Python and the Pygame library (installed in a local astral uv virtual environment within the project directory), Create a "Conway's Game of Life" simulation for a forest on a hexagonal grid. each hexagonal tile has a state, and can be in the state of grass, tree, dead tree, fire or ashes. The tiles transition from one state to another based on the surrounding (neighbor) tiles, and time (measured in number of game turns).

# Rules:
The game starts with a screen that lets the user adjust sliders for:
1. tile count. when the game starts, tiles will be arranged in a tesselating grid, radiating out from the center, so count can be set to 1, 7, 26. etc)
2. number of trees. the initial number of tiles in the "tree" state, spread randomly around the grid. there can't be more trees than there are tiles, so this slider can only range from 1 to [tile_count] trees.
3. tree lifespan. how many turns a tree lives until it transitions into a "dead tree."
4. dead tree lifespan. how many turns it takes for a dead tree to decompose into grass.
5. fire chance. percent chance that a tile spontaneously transitions to the "fire" state on each turn. this chance can be set from 0.01% to 1%.

Once the user hits the "Start" button, the grid is populated entirely with grass, then [number_of_trees] tiles are randomly selected to be "tree". the turns tick by, one turn per 2 seconds (adjustable with a slider at the bottom, from 1 turn per 5 seconds, to 10 turns per second). The game ends when there are no more trees, or when the user hits the "End Simulation" button.
On each turn:
1. there is a chance [fire_chance] that a random tile will spontaneously become fire.
2. each tile in the grid determines what its next state will be when the turn ends (more on that in the "transitions" section).

When the turn ends, the next turn begins with all the tiles in their determined new states.

## transitions
the tiles transition from one state to another as described in the pattern below, [state] -> [new state]:
### grass
grass -> tree if 2 of its neighbors are tree
grass -> fire if 2 of its neighbors are fire.
### tree
tree -> dead tree if it reaches the end of its lifespan.
tree -> fire if 3 of its neighbors is fire.
### dead tree
dead tree -> fire if 1 of its neighbors is fire.
dead tree -> grass if it reaches the end of its lifespan.
### fire
fire -> ash
### ash
ash -> grass
