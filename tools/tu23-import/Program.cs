using System.Security.Cryptography;
using RecompSetup;

if (args.Length != 2)
{
    Console.Error.WriteLine("Uso: Tu23Import <arquivo STFS> <pasta vazia>");
    return 2;
}

try
{
    if (!StfsPackage.LooksLikePackage(args[0]))
        throw new InvalidDataException("Selecione um pacote de atualização Xbox 360 (CON, LIVE ou PIRS).");

    using var package = new StfsPackage(args[0]);
    if (package.ContentType != StfsPackage.ContentTypeInstaller ||
        package.Execution.TitleId != KnownGame.TitleId)
        throw new InvalidDataException("O arquivo não é uma atualização de LEGO Dimensions para Xbox 360.");

    var entries = new Dictionary<string, StfsPackage.Entry>(StringComparer.OrdinalIgnoreCase);
    foreach (var entry in package.Entries)
    {
        string relative = entry.Path.Replace('\\', '/');
        if (relative.Split('/').Any(part => part is "" or "." or ".." ||
                                           part.Any(c => char.IsControl(c) || c == ':')) ||
            !entries.TryAdd(relative, entry))
            throw new InvalidDataException("O pacote contém um caminho inválido ou duplicado.");
    }

    foreach (string required in KnownGame.UpdateRequiredFiles)
    {
        if (!entries.TryGetValue(required, out var entry) || entry.IsDirectory)
            throw new InvalidDataException($"O pacote não contém {required}.");
    }

    string destination = Path.GetFullPath(args[1]);
    if (Directory.EnumerateFileSystemEntries(destination).Any())
        throw new IOException("A pasta temporária do TU23 precisa estar vazia.");

    long bytes = entries.Values.Where(entry => !entry.IsDirectory).Sum(entry => (long)entry.Length);
    if (bytes > new FileInfo(args[0]).Length)
        throw new InvalidDataException("Os arquivos do pacote excedem o tamanho do STFS.");

    var executablePatch = entries["Default.xexp"];
    string patchPath = Path.Combine(destination, "default.xexp");
    package.Extract(executablePatch, patchPath);
    using (var patch = File.OpenRead(patchPath))
    {
        string hash = Convert.ToHexString(SHA256.HashData(patch)).ToLowerInvariant();
        if (hash == KnownGame.Update24XexpSha256)
            throw new InvalidDataException("Você selecionou o TU24. Escolha o arquivo do TU23.");
        if (hash != KnownGame.UpdateXexpSha256)
            throw new InvalidDataException("O Default.xexp do pacote não corresponde ao TU23 esperado.");
    }

    foreach (var (relative, entry) in entries)
    {
        if (entry == executablePatch)
            continue;
        string target = Path.Combine(destination, relative);
        if (entry.IsDirectory)
            Directory.CreateDirectory(target);
        else
        {
            Console.WriteLine($"Extraindo TU23 • {relative}");
            package.Extract(entry, target);
        }
    }
    return 0;
}
catch (Exception error) when (error is IOException or InvalidDataException or
                                   ArgumentException or UnauthorizedAccessException or IndexOutOfRangeException)
{
    Console.Error.WriteLine(error.Message);
    return 1;
}
