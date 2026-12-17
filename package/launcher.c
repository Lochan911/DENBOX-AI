/* DENBOX AI native launcher. Becomes "DENBOX AI.app/Contents/MacOS/DENBOX AI".
 *
 * A Mach-O main executable for the app bundle, so that macOS describes the bundle as an app
 * with a native arm64 program instead of "app bundle with generic". It contains no launch
 * logic of its own: it finds the bundle it is in and replaces itself with
 *
 *     /bin/zsh -f <bundle>/Contents/Resources/launcher.zsh
 *
 * The -f flag skips user shell startup files. The existing package/launcher.zsh
 * handles data, logs, dialogs, and the final exec of Python. The script works out its
 * own location as ${0:A:h:h}, which is <bundle>/Contents both from Contents/MacOS/ and from
 * Contents/Resources/.
 *
 * Paths: the bundle is located from the path the kernel used to start this program
 * (_NSGetExecutablePath), fully resolved with realpath. argv[0], the working directory and
 * the environment are never used to find anything. The resolved program must sit directly in
 * a folder ".../Contents/MacOS"; the script must be a regular file, not a link. Both the
 * shell and the script are passed as absolute paths. Any failure stops with exit code 1
 * before anything is started.
 *
 * Arguments: none are forwarded. The script ignores its arguments, and forwarding nothing
 * means no launch argument can ever be read by zsh as an option. The environment is passed
 * on untouched, as the kernel does for the script today.
 */
#include <limits.h>
#include <mach-o/dyld.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

static const char SHELL[] = "/bin/zsh";
static const char PROGRAM_DIR[] = "/Contents/MacOS";
static const char SCRIPT[] = "/Resources/launcher.zsh";

static int stop(const char *why) {
    fprintf(stderr, "DENBOX AI launcher: %s\n", why);
    return 1;
}

int main(int argc, char **argv) {
    (void)argc;
    (void)argv;

    char started[PATH_MAX];
    uint32_t size = sizeof started;
    if (_NSGetExecutablePath(started, &size) != 0)
        return stop("the path of this program is too long.");

    char here[PATH_MAX];
    if (realpath(started, here) == NULL)
        return stop("the path of this program could not be resolved.");

    char *name = strrchr(here, '/');                 /* .../Contents/MacOS/<name> */
    if (name == NULL || name == here || name[1] == '\0')
        return stop("this program is not inside an app.");
    *name = '\0';                                    /* .../Contents/MacOS */

    size_t length = strlen(here), tail = sizeof PROGRAM_DIR - 1;
    if (length <= tail || strcmp(here + length - tail, PROGRAM_DIR) != 0)
        return stop("this program is not inside an app.");
    here[length - (sizeof "/MacOS" - 1)] = '\0';     /* .../Contents */

    char script[PATH_MAX];
    int written = snprintf(script, sizeof script, "%s%s", here, SCRIPT);
    if (written < 0 || (size_t)written >= sizeof script)
        return stop("the path of this app is too long.");

    struct stat found;
    if (lstat(script, &found) != 0 || !S_ISREG(found.st_mode))
        return stop("this copy of DENBOX AI is incomplete. Download it again.");

    char shell[sizeof SHELL];
    memcpy(shell, SHELL, sizeof SHELL);
    /* Keep user shell startup files out of GUI launches. */
    char *const command[] = {shell, "-f", script, NULL};
    execv(SHELL, command);
    return stop("the launcher could not be started.");
}
