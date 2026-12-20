namespace DimensionsModManager;

internal static class CaseInsensitivePath
{
    // Keep on-disk spelling for existing components and retain the spelling
    // requested by the caller for the suffix of a new file or directory.
    public static string Resolve(string path)
    {
        string fullPath = Path.GetFullPath(path);
        if (File.Exists(fullPath) || Directory.Exists(fullPath))
        {
            return fullPath;
        }

        string resolved = Path.GetPathRoot(fullPath)!;
        string[] components = fullPath[resolved.Length..].Split(
            Path.DirectorySeparatorChar, StringSplitOptions.RemoveEmptyEntries);
        foreach (string component in components)
        {
            string exact = Path.Combine(resolved, component);
            if (File.Exists(exact) || Directory.Exists(exact) || !Directory.Exists(resolved))
            {
                resolved = exact;
                continue;
            }

            string? match = null;
            foreach (string entry in Directory.EnumerateFileSystemEntries(resolved))
            {
                if (!string.Equals(Path.GetFileName(entry), component, StringComparison.OrdinalIgnoreCase))
                {
                    continue;
                }
                if (match != null)
                {
                    throw new IOException($"Ambiguous spelling for '{exact}': '{match}' and '{entry}'.");
                }
                match = entry;
            }
            resolved = match ?? exact;
        }
        return resolved;
    }
}
