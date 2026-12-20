namespace RecompSetup;

/// <summary>What the recomp was generated from. Anything else will not run.</summary>
public static class KnownGame
{
    public const uint TitleId = 0x5752084B;
    public const uint MediaId = 0x72B1DD2A;
    // SHA-256 of Title Update 23's Default.xexp. The .xexp carries no execution
    // info of its own, so the hash is the identity check.
    public const string UpdateXexpSha256 = "a5169f508036d024312537d3ce64c07bf0680a87d9e0a282ff80461cf4a646a9";
    public const long UpdateXexpSize = 11114496;
    // TU24 exists and is what most "latest title update" links now hand out. Its
    // container has the SAME file name as TU23 (tu00000003_00000000), so people
    // cannot tell them apart - hence naming it in the error instead of just
    // saying no. The recomp is generated from the TU23 image and cannot use it.
    public const string Update24XexpSha256 = "272f465c020017917168d6fc4a0cf5b7a6e71c591ff77d7af207561913719a34";
    public const long Tu23PackageSize = 2069790720;
    public const long Tu24PackageSize = 2127081472;
    public static readonly string[] UpdateRequiredFiles = { "Default.xexp", "PATCH.DAT", "PATCH.HDR" };
    public static readonly string[] GameRequiredFiles = { "Default.xex", "GAME.DAT", "GAME.HDR" };
    // Every archive on this disc build, with its exact size. A dump whose copy
    // stopped part way still has Default.xex and GAME.DAT, starts, and then
    // renders a black world, because the levels are in the archives that never
    // arrived. GAME.DAT/HDR are left out: mod tools patch them in place.
    public static readonly (string Name, long Size)[] DiscArchives =
    {
        ("GAME0.DAT", 2138287423), ("GAME0.HDR", 1294147),
        ("GAME1.DAT", 278177176), ("GAME1.HDR", 1880732),
        ("GAME2.DAT", 1311977060), ("GAME2.HDR", 1543784),
        ("GAME3.DAT", 2137634708), ("GAME3.HDR", 707992),
        ("GAME4.DAT", 1074093029), ("GAME4.HDR", 411881),
        ("INSTALL0_.DAT", 47503585), ("INSTALL0_.HDR", 1980144),
        ("INSTALL0_0.DAT", 64558277), ("INSTALL0_0.HDR", 2009913),
        ("INSTALL0_1.DAT", 46544891), ("INSTALL0_1.HDR", 807873),
    };
}
