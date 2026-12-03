// What the framework calls on its web page, for a page that starts the game with callMain.

// The game ended (Quit, in the main menu): as when a program exits
window.onGameExit = () => Module.onExit?.(0);
