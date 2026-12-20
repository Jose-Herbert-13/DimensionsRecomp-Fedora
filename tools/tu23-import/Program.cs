using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using RecompSetup;

bool dlc = args.Length == 4 && args[0] == "--dlc";
if (!dlc && args.Length != 2)
{
    Console.Error.WriteLine("Uso: Tu23Import <arquivo STFS> <pasta vazia>");
    return 2;
}

try
{
    string source = args[dlc ? 1 : 0];
    string destination = Path.GetFullPath(args[dlc ? 2 : 1]);
    if (!StfsPackage.LooksLikePackage(source))
        throw new InvalidDataException("Selecione um pacote STFS Xbox 360 (CON, LIVE ou PIRS).");

    using var package = new StfsPackage(source);
    uint expectedType = dlc ? StfsPackage.ContentTypeMarketplace : StfsPackage.ContentTypeInstaller;
    if (package.ContentType != expectedType ||
        package.Execution.TitleId != KnownGame.TitleId)
        throw new InvalidDataException("O tipo de pacote ou o jogo não corresponde à operação selecionada.");

    var entries = new Dictionary<string, StfsPackage.Entry>(StringComparer.OrdinalIgnoreCase);
    foreach (var entry in package.Entries)
    {
        string relative = entry.Path.Replace('\\', '/');
        if (relative.Split('/').Any(part => part is "" or "." or ".." ||
                                           part.Any(c => char.IsControl(c) || c == ':')) ||
            !entries.TryAdd(relative, entry))
            throw new InvalidDataException("O pacote contém um caminho inválido ou duplicado.");
    }

    if (Directory.EnumerateFileSystemEntries(destination).Any())
        throw new IOException("A pasta temporária de extração precisa estar vazia.");

    long bytes = entries.Values.Where(entry => !entry.IsDirectory).Sum(entry => (long)entry.Length);
    if (bytes > new FileInfo(source).Length)
        throw new InvalidDataException("Os arquivos do pacote excedem o tamanho do STFS.");

    if (dlc)
    {
        var header = DlcHeader(source, package, entries);
        foreach (var (relative, entry) in entries)
        {
            string target = Path.Combine(destination, relative);
            if (entry.IsDirectory)
                Directory.CreateDirectory(target);
            else
                package.Extract(entry, target);
        }
        using var output = new FileStream(args[3], FileMode.CreateNew);
        output.Write(header);
        Console.WriteLine($"DLC extraído: {package.DisplayName}");
        return 0;
    }

    foreach (string required in KnownGame.UpdateRequiredFiles)
    {
        if (!entries.TryGetValue(required, out var entry) || entry.IsDirectory)
            throw new InvalidDataException($"O pacote não contém {required}.");
    }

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

static byte[] DlcHeader(string source, StfsPackage package,
                        Dictionary<string, StfsPackage.Entry> entries)
{
    string name = Path.GetFileName(source).ToUpperInvariant();
    if (!Regex.IsMatch(name, @"\A[0-9A-F]{42}\z"))
        throw new InvalidDataException("Mantenha o nome original do pacote de DLC (42 caracteres hexadecimais).");

    bool HasFile(string path) => entries.TryGetValue(path, out var entry) && !entry.IsDirectory;
    var archives = entries.Keys.Where(path => path.EndsWith(".DAT2", StringComparison.OrdinalIgnoreCase)).ToArray();
    if (!HasFile("spa.bin") || archives.Length == 0 ||
        archives.Any(path => !HasFile(path) || !HasFile(Path.ChangeExtension(path, ".HDR2"))))
        throw new InvalidDataException("O pacote não contém os arquivos de DLC esperados.");

    // Only import content that grants an unrestricted license in its own
    // marketplace metadata. Do not convert account-bound licenses to global ones.
    uint license = 0;
    using (var input = File.OpenRead(source))
    {
        input.Position = 0x22C;
        Span<byte> licenses = stackalloc byte[0x100];
        input.ReadExactly(licenses);
        for (int i = 0; i < licenses.Length; i += 16)
        {
            var record = licenses.Slice(i, 16);
            if (BinaryPrimitives.ReadUInt64BigEndian(record) == ulong.MaxValue &&
                BinaryPrimitives.ReadUInt32BigEndian(record[12..]) != 0)
                license |= BinaryPrimitives.ReadUInt32BigEndian(record[8..]);
        }
    }
    if (package.Magic == "CON " || license == 0)
        throw new InvalidDataException("O pacote precisa conter uma licença de uso sem vínculo a conta ou console.");

    // Serialize the XContent record in the format used by the runtime.
    var header = new byte[0x14C];
    BinaryPrimitives.WriteUInt32BigEndian(header, 1);
    BinaryPrimitives.WriteUInt32BigEndian(header.AsSpan(0x004), package.ContentType);
    string title = string.IsNullOrEmpty(package.DisplayName) ? name : package.DisplayName;
    Encoding.BigEndianUnicode.GetBytes(title.AsSpan(0, Math.Min(title.Length, 127)), header.AsSpan(0x008, 256));
    Encoding.ASCII.GetBytes(name, header.AsSpan(0x108, 42));
    BinaryPrimitives.WriteUInt32BigEndian(header.AsSpan(0x140), KnownGame.TitleId);
    BinaryPrimitives.WriteUInt32LittleEndian(header.AsSpan(0x148), license);
    return header;
}
