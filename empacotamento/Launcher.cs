using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Threading.Tasks;
using System.Windows.Forms;
using System.Reflection;

[assembly: AssemblyTitle("Concurso Simulator")]
[assembly: AssemblyProduct("Concurso Simulator")]
[assembly: AssemblyFileVersion("0.1.0.2")]

sealed class Launcher : Form
{
    readonly string root = AppDomain.CurrentDomain.BaseDirectory;
    readonly Label status = new Label();
    readonly Button abrir = new Button();
    Process servidor;
    String endereco;

    [STAThread]
    static void Main()
    {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        Application.Run(new Launcher());
    }

    Launcher()
    {
        Text = "Concurso Simulator";
        ClientSize = new Size(390, 138);
        StartPosition = FormStartPosition.CenterScreen;
        FormBorderStyle = FormBorderStyle.FixedDialog;
        MaximizeBox = false;

        var titulo = new Label { Text = "Concurso Simulator", AutoSize = true,
            Location = new Point(16, 15), Font = new Font(Font, FontStyle.Bold) };
        status.Text = "Preparando o aplicativo…";
        status.SetBounds(16, 43, 355, 38);
        abrir.Text = "Abrir no navegador";
        abrir.Enabled = false;
        abrir.SetBounds(16, 92, 160, 30);
        abrir.Click += delegate { AbrirNavegador(); };
        var fechar = new Button { Text = "Encerrar" };
        fechar.SetBounds(258, 92, 116, 30);
        fechar.Click += delegate { Close(); };
        Controls.AddRange(new Control[] { titulo, status, abrir, fechar });
        Shown += async delegate { await Iniciar(); };
    }

    async Task Iniciar()
    {
        try
        {
            var python = Path.Combine(root, "runtime", "python.exe");
            var app = Path.Combine(root, "app");
            if (!File.Exists(python) || !File.Exists(Path.Combine(app, "app.py")))
                throw new IOException("Extraia o ZIP inteiro e mantenha o executável junto das pastas app e runtime.");
            // Encontra uma porta livre; o Streamlit só escuta neste computador.
            int porta;
            var reserva = new TcpListener(IPAddress.Loopback, 0);
            reserva.Start();
            try { porta = ((IPEndPoint)reserva.LocalEndpoint).Port; }
            finally { reserva.Stop(); }
            endereco = "http://127.0.0.1:" + porta;
            var inicio = new ProcessStartInfo(python,
                "-B -m streamlit run app.py --global.developmentMode=false --server.address=127.0.0.1 --server.port=" + porta
                + " --server.headless=true --server.fileWatcherType=none --browser.gatherUsageStats=false"
                + " --server.enableCORS=true --server.enableXsrfProtection=true --client.toolbarMode=minimal");
            inicio.WorkingDirectory = app;
            inicio.UseShellExecute = false;
            inicio.CreateNoWindow = true;
            inicio.EnvironmentVariables["BANCO_QUESTOES_DIR"] = Path.Combine(root, "BancoQuestoes");
            servidor = Process.Start(inicio);
            using (var navegador = new WebClient { Proxy = null })
            {
                for (int i = 0; i < 120; ++i)
                {
                    if (IsDisposed || Disposing) return;
                    if (servidor.HasExited) throw new IOException("O serviço local foi encerrado antes de abrir.");
                    try
                    {
                        var resposta = await navegador.DownloadStringTaskAsync(new Uri(endereco + "/_stcore/health"));
                        if (resposta.Trim() == "ok" && !servidor.HasExited)
                        {
                            if (IsDisposed || Disposing) return;
                            status.Text = "Aberto no navegador. Use Encerrar quando terminar.";
                            abrir.Enabled = true;
                            AbrirNavegador();
                            return;
                        }
                    }
                    catch (WebException) { }
                    await Task.Delay(250);
                }
            }
            throw new IOException("O aplicativo demorou demais para abrir.");
        }
        catch (Exception erro)
        {
            if (IsDisposed || Disposing) return;
            status.Text = "Não foi possível abrir o aplicativo.";
            PararServidor();
            MessageBox.Show(this, erro.Message, Text, MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
    }

    void AbrirNavegador()
    {
        try { Process.Start(new ProcessStartInfo(endereco) { UseShellExecute = true }); }
        catch (Exception)
        {
            status.Text = "Abra este endereço no navegador: " + endereco;
            MessageBox.Show(this, endereco, Text, MessageBoxButtons.OK, MessageBoxIcon.Information);
        }
    }

    protected override void OnFormClosed(FormClosedEventArgs e)
    {
        PararServidor();
        base.OnFormClosed(e);
    }

    void PararServidor()
    {
        if (servidor == null) return;
        try { if (!servidor.HasExited) servidor.Kill(); }
        catch (InvalidOperationException) { }
    }
}
