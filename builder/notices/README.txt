MW2 for PS5 builder
===================

This makes Call of Duty: Modern Warfare 2 (2009) multiplayer for a PlayStation 5
that already runs homebrew, from YOUR OWN Xbox 360 disc. It is the easy way to
build https://github.com/brendongl/mw2-ps5.

There is no game in this download. The builder reads the game from your disc
image on your computer. What it makes contains your game, so keep it to
yourself: do not share the output folder.


What you need
-------------
  * An .iso of your own Modern Warfare 2 Xbox 360 disc: the USA/Europe disc,
    version 1.0.557. Other regions do not work yet.
  * About 14 GB of free disk space, 4 GB of memory, and an internet connection
    for one small download (title update 6, 1.6 MB, checked before use).
  * 3 to 20 minutes, depending on your computer. Most of it is the
    "Compile for the PS5" step.
  * Linux only: a C compiler. Ubuntu/Debian: sudo apt install gcc


How to use it
-------------
  Windows   Unpack the zip (right-click, Extract All). Open the folder and
            double-click "Build MW2 for PS5". A page opens in your browser.
  Linux     Unpack, then run ./build-mw2-ps5.sh

  1. Choose your disc image.
  2. Press Build and wait. You can close the page; keep the black window open.
     If it stops or you close it, start it again: it carries on where it was.
  3. Send the result to your console from the same page (it needs an FTP
     server running on the PS5), or copy the folder  output/PPSA93342  to
     /data/homebrew/PPSA93342  yourself.

Keep the builder somewhere with a short path and no unusual characters, for
example C:\mw2-ps5-builder.

If something goes wrong, the page says what and what to try. The full record
is app/work/build.log. To ask for help, open an issue at
https://github.com/brendongl/mw2-ps5/issues and attach that file. Never attach
game files, your disc image or anything from the output folder.


On the console
--------------
  * A new tile, "MW2 Recompiled", appears on the home screen once your
    homebrew loader (for example ShadowMountPlus) has picked the folder up.
    If it does not, restart the loader or the console once.
  * Start the tile. Player 1 is the PS5 user who started it.
  * Every other player signs in to their own PS5 user (a guest works) with
    their controller, then joins from the game's split-screen menu.
  * Saves and settings are kept in /data/mw2-ps5 and survive rebuilding.


Legal
-----
You need to own the game. Dumping your own disc and running homebrew on your
own console may be restricted where you live; that is yours to check. This
project is not affiliated with or endorsed by Activision, Infinity Ward, Sony
Interactive Entertainment or Microsoft.

The builder is free software (GPL-3.0-only, LICENSE.txt). The tools it carries
and their licences and sources are listed in app/tools/THIRD-PARTY.txt.
