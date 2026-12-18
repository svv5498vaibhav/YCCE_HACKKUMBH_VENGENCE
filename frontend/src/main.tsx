import {
  useEffect,
  useRef,
  useState,
  type ReactNode,
  type FormEvent,
} from "react";
import { createRoot } from "react-dom/client";
import {
  BrowserRouter,
  Routes,
  Route,
  Link,
  NavLink,
  useLocation,
  useNavigate,
  useParams,
  Navigate,
} from "react-router-dom";
import {
  ArrowLeft,
  ArrowUpRight,
  BookOpen,
  ChevronRight,
  Database,
  Dna,
  FileChartColumn,
  FolderOpen,
  GitFork,
  Globe2,
  LayoutGrid,
  List,
  Menu,
  Network,
  PanelLeft,
  Plus,
  Scissors,
  Search,
  Sprout,
  Upload,
  X,
  HardDrive,
  Leaf,
} from "lucide-react";
import { api, type Dataset, type Project } from "./api";
import Landscape from "./Landscape";
import "@fontsource-variable/inter";
import "./style.css";

const pages = [
  ["projects", "Projects", FolderOpen],
  ["datasets", "Datasets & QC", Database],
  ["genomics", "Comparative Genomics", Dna],
  ["crispr", "CRISPR", Scissors],
  ["population", "Population Genetics", Network],
  ["breeding", "Breeding & Rescue", GitFork],
  ["ecology", "Ecology & Climate", Globe2],
  ["reports", "Reports", FileChartColumn],
] as const;
const date = (v: string) =>
  new Date(v).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });

function Workspace() {
  const { pathname } = useLocation();
  const current = pages.find(([slug]) => pathname.split("/")[1] === slug);
  const [menu, setMenu] = useState(false);
  const [guide, setGuide] = useState(false);
  const [database, setDatabase] = useState("");
  useEffect(() => {
    let active = true;
    const check = () =>
      api
        .health()
        .then((r) => {
          if (active) setDatabase(r.database);
        })
        .catch(() => {
          if (active) setDatabase("offline");
        });
    check();
    const timer = setInterval(check, 15000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [pathname]);
  return (
    <div className={menu ? "shell toggled" : "shell"}>
      <button
        className="scrim"
        aria-label="Close navigation"
        onClick={() => setMenu(false)}
      />
      <aside>
        <Link className="brand" to="/projects" onClick={() => setMenu(false)}>
          <Dna size={37} strokeWidth={2.2} />
          GeneArk
        </Link>
        <nav>
          {pages.map(([slug, label, Icon], i) => (
            <div key={slug}>
              {i === 0 && <h3>Workspace</h3>}
              {i === 2 && <h3>Analysis</h3>}
              {i === 7 && <h3>Outputs</h3>}
              <NavLink to={"/" + slug} onClick={() => setMenu(false)}>
                <Icon />
                {label}
              </NavLink>
            </div>
          ))}
        </nav>
        <div className="status">
          <HardDrive />
          <div>
            <strong>
              {database === "postgresql"
                ? "PostgreSQL"
                : database === "sqlite"
                  ? "Local workspace"
                  : "Workspace"}
            </strong>
            <small>
              <i
                className={database === "offline" || !database ? "gray" : ""}
              />
              {database === "offline"
                ? "API unavailable"
                : database
                  ? "API connected"
                  : "Connecting…"}
            </small>
          </div>
        </div>
      </aside>
      <div className="min-w-0 flex-1">
        <header>
          <button
            className="icon"
            aria-label="Toggle navigation"
            onClick={() => setMenu(!menu)}
          >
            <PanelLeft className="desktop" />
            <Menu className="mobile" />
          </button>
          <span className="crumb">Workspace</span>
          <ChevronRight size={15} />
          <b>{current?.[1] ?? "Page"}</b>
          <button className="guide" onClick={() => setGuide(true)}>
            <BookOpen />
            Quick guide
          </button>
        </header>
        <main key={pathname}>
          <Routes>
            <Route path="/" element={<Navigate to="/projects" replace />} />
            <Route
              path="/projects"
              element={
                <Load get={overview}>
                  {([p, d]) => <Dashboard projects={p} datasets={d} />}
                </Load>
              }
            />
            <Route path="/projects/:id" element={<Detail />} />
            <Route
              path="/datasets"
              element={
                <Load get={overview}>
                  {([p, d]) => <Datasets projects={p} datasets={d} />}
                </Load>
              }
            />
            {pages.slice(2).map(([slug, title, Icon]) => (
              <Route
                key={slug}
                path={"/" + slug}
                element={
                  <section className="empty panel">
                    <Icon />
                    <h2>{title}</h2>
                    <p>
                      This module is planned. No analysis or report generation
                      is available yet.
                    </p>
                    <Link to="/projects">Back to projects</Link>
                  </section>
                }
              />
            ))}
            <Route
              path="*"
              element={
                <Link to="/projects">Page not found. Return to projects</Link>
              }
            />
          </Routes>
        </main>
      </div>
      {guide && (
        <Modal title="Quick guide" close={() => setGuide(false)}>
          <ol className="list-decimal pl-5 space-y-4">
            <li>
              Choose <b>New project</b> and give your study a name. Species and
              description are optional.
            </li>
            <li>
              Open the project and select <b>Add dataset</b>. Record its source
              and choose a local file.
            </li>
            <li>
              Visit <b>Datasets & QC</b> to review file sizes and SHA-256
              checksums across projects.
            </li>
          </ol>
          <p className="mt-5">
            Files are stored on the server disk. QC, scientific analyses and
            reports are planned.
          </p>
        </Modal>
      )}
    </div>
  );
}

const overview = () => Promise.all([api.projects(), api.datasets()]);
function Load<T>({
  get,
  children,
}: {
  get: () => Promise<T>;
  children: (data: T) => ReactNode;
}) {
  const [data, setData] = useState<T>();
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    get()
      .then((r) => {
        if (active) setData(r);
      })
      .catch((e) => {
        if (active) setError(e.message);
      });
    return () => {
      active = false;
    };
  }, [get]);
  if (error)
    return (
      <section className="empty panel" role="alert">
        <p>{error}</p>
        <button className="primary" onClick={() => location.reload()}>
          Retry
        </button>
        <Link to="/projects">Projects</Link>
      </section>
    );
  if (!data) return <p role="status">Loading workspace…</p>;
  return children(data);
}

function Dashboard({
  projects,
  datasets,
}: {
  projects: Project[];
  datasets: Dataset[];
}) {
  const [query, setQuery] = useState("");
  const [list, setList] = useState(false);
  const [create, setCreate] = useState(false);
  const matches = projects.filter((p) =>
    (p.name + " " + p.species)
      .toLowerCase()
      .includes(query.trim().toLowerCase()),
  );
  const species = new Set(
    projects.map((p) => p.species.toLowerCase()).filter(Boolean),
  );
  const stats = [
    ["Total projects", projects.length, FolderOpen],
    ["Species", species.size, Leaf],
    ["Datasets", datasets.length, Database],
  ] as const;
  return (
    <>
      <section className="hero">
        <Landscape />
        <div className="relative">
          <h1>Projects</h1>
          <p>Manage your genetic rescue and rewilding studies.</p>
          <button className="primary" onClick={() => setCreate(true)}>
            <Plus />
            New project
          </button>
        </div>
      </section>
      <div className="stats">
        {stats.map(([label, value, Icon]) => (
          <div className="panel stat" key={label}>
            <span>
              <Icon size={23} />
            </span>
            <div>
              {label}
              <strong>{value}</strong>
            </div>
          </div>
        ))}
      </div>
      <section>
        <div className="toolbar">
          <h2>All projects</h2>
          <label className="search">
            <Search />
            <input
              type="search"
              aria-label="Search projects"
              placeholder="Search projects..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </label>
          <div className="switch">
            {[LayoutGrid, List].map((Icon, i) => (
              <button
                key={i}
                aria-label={i ? "List view" : "Grid view"}
                aria-pressed={list === !!i}
                onClick={() => setList(!!i)}
              >
                <Icon />
              </button>
            ))}
          </div>
        </div>
        {!matches.length ? (
          <div className="empty panel">
            <div className="seed">
              <Sprout size={34} />
            </div>
            <h2>
              {projects.length ? "No matching projects" : "No projects yet"}
            </h2>
            <p>
              {projects.length
                ? "Try a different name or species."
                : "Create your first project to start organizing your research."}
            </p>
            {projects.length ? (
              <button onClick={() => setQuery("")}>Clear search</button>
            ) : (
              <button className="secondary" onClick={() => setCreate(true)}>
                <Plus />
                Create project
              </button>
            )}
          </div>
        ) : (
          <div className={list ? "rows" : "cards"}>
            {matches.map((p) => (
              <Link
                key={p.id}
                className="panel project"
                to={"/projects/" + p.id}
              >
                <FolderOpen />
                <div className="flex-1">
                  <h2>{p.name}</h2>
                  <p>{p.species}</p>
                </div>
                <small>{date(p.created_at)}</small>
                <ArrowUpRight />
              </Link>
            ))}
          </div>
        )}
      </section>
      {create && <Editor close={() => setCreate(false)} />}
    </>
  );
}

function Modal({
  title,
  close,
  children,
  busy = false,
}: {
  title: string;
  close: () => void;
  children: ReactNode;
  busy?: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current!;
    dialog.showModal();
    return () => dialog.close();
  }, []);
  return (
    <dialog
      ref={ref}
      aria-label={title}
      onCancel={(e) => (busy ? e.preventDefault() : close())}
    >
      <div className="flex justify-between mb-5">
        <h2>{title}</h2>
        <button aria-label="Close" disabled={busy} onClick={close}>
          <X />
        </button>
      </div>
      {children}
    </dialog>
  );
}

function Editor({
  close,
  id,
  onUpload,
}: {
  close: () => void;
  id?: string;
  onUpload?: (d: Dataset) => void;
}) {
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const title = id ? "Add dataset" : "New project";
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    setBusy(true);
    setError("");
    try {
      if (id && onUpload) {
        onUpload(await api.upload(id, form));
        close();
      } else {
        const name = String(form.get("name")).trim();
        if (!name) throw Error("Enter a project name.");
        const p = await api.create({
          name,
          species: String(form.get("species")),
          description: String(form.get("description")),
        });
        navigate("/projects/" + p.id);
      }
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }
  return (
    <Modal close={close} title={title} busy={busy}>
      <form onSubmit={submit}>
        {id ? (
          <>
            <label>
              File
              <input required name="file" type="file" />
            </label>
            <label>
              Source
              <input
                required
                name="source"
                placeholder="Accession, URL or origin"
                maxLength={500}
              />
            </label>
          </>
        ) : (
          <>
            <label>
              Project name
              <input
                name="name"
                required
                maxLength={120}
                placeholder="e.g. Alpine ibex recovery"
              />
            </label>
            <label>
              Species (optional)
              <input
                name="species"
                maxLength={150}
                placeholder="e.g. Capra ibex"
              />
            </label>
            <label>
              Description (optional)
              <textarea name="description" rows={4} maxLength={2000} />
            </label>
          </>
        )}
        {error && <p role="alert">{error}</p>}
        <div className="flex justify-end gap-5 mt-6">
          <button type="button" disabled={busy} onClick={close}>
            Cancel
          </button>
          <button className="primary" disabled={busy}>
            {busy ? "Saving…" : id ? title : "Create project"}
          </button>
        </div>
      </form>
    </Modal>
  );
}

function Detail() {
  const { id } = useParams();
  return (
    <>
      <Link className="inline-flex gap-2 items-center mb-6" to="/projects">
        <ArrowLeft size={16} />
        All projects
      </Link>
      <Load get={() => Promise.all([api.project(id!), api.datasets()])}>
        {([project, datasets]) => (
          <>
            <section className="panel p-7 mb-8">
              <small>Created {date(project.created_at)}</small>
              <h1>{project.name}</h1>
              <em>{project.species}</em>
              <p className="mt-4 whitespace-pre-wrap">{project.description}</p>
            </section>
            <Datasets
              projects={[project]}
              datasets={datasets.filter((d) => d.project_id === project.id)}
              id={project.id}
            />
          </>
        )}
      </Load>
    </>
  );
}

function Datasets({
  projects,
  datasets,
  id,
}: {
  projects: Project[];
  datasets: Dataset[];
  id?: string;
}) {
  const [add, setAdd] = useState(false);
  const [files, setFiles] = useState(datasets);
  return (
    <>
      <div className="toolbar">
        <h2 className="mr-auto">{id ? "Datasets" : "Datasets & QC"}</h2>
        {id && (
          <button className="primary" onClick={() => setAdd(true)}>
            <Upload />
            Add dataset
          </button>
        )}
      </div>
      {!id && (
        <p className="mb-4">
          Add files from a project. Checksums verify file identity. Scientific
          QC is pending.
        </p>
      )}
      {files.length === 0 ? (
        <div className="empty panel">
          <Database />
          <h2>No datasets yet</h2>
          {!id && <Link to="/projects">View projects</Link>}
        </div>
      ) : (
        files.map((d) => (
          <article key={d.id} className="panel p-5 mb-3">
            <Link to={"/projects/" + d.project_id}>
              {projects.find((p) => p.id === d.project_id)?.name}
            </Link>
            <h2>{d.filename}</h2>
            <p>
              {d.size_bytes.toLocaleString()} bytes · {date(d.created_at)} ·
              Source — {d.source}
            </p>
            <small>
              SHA-256 <code>{d.sha256}</code>
            </small>
          </article>
        ))
      )}
      {add && (
        <Editor
          id={id}
          close={() => setAdd(false)}
          onUpload={(d) => setFiles([d, ...files])}
        />
      )}
    </>
  );
}
createRoot(document.getElementById("root")!).render(
  <BrowserRouter>
    <Workspace />
  </BrowserRouter>,
);
