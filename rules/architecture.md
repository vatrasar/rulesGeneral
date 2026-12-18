---
trigger: always_on
---

# Project Architecture

## Folders architecture

**Important Note on Project Root:**
The actual project is located inside a folder named `project`. The folders described below, such as `src`, `assets`,itp , are located *inside* this `project` folder. For the AI agent, the "root" folder is located "above" the `project` folder itself.

### Src

In this folder, you can find folders in which you will work most often.

- **Features:** Here we keep folders related to specific features. Each feature must have a separate folder. Inside this folder, there should be the following folders:
  
  - UI - here should be folders for the screens, FeatureStyles and FeatureComponents.
  - Domain - and in that folder you can add folders for services, models ,usecases, enums and ect if needed
  - Resources here you put file with strings
    you can also add additional folders (like for example "services" for services related to feature) if needed.
    Additionally, all features (except the feature named Shell) must have a file named NameModule.cs (e.g., for a feature named Malpa, it should be the file MalpaModule.cs). This file should contain the registration of routes for the given feature. The modules themselves are later registered in the AppBootstrapper.cs file.

- **Infrastructure:** Here we have 
* folder navigation and inside of it files: AppBootstrapper and IFeatureModule. AppBootstrapper is used for registering modules. It also contains the routing state. IFeatureModule is the base interface for all modules.

* folder data and inside of it folder Repositories, folder Migrations, and file NameOfAppDbContext
- **Shared:** It is best to put here UI elements that are shared across multiple features.You can find there folders like
  
  - Resources with GlobalStrings.resx file inside it.
  - GlobalStyles with styles files used across several features in app
  - GlobalComponents for custom components (for example custom buttons)

- **Core:** Here you can put some services, enums, models shared by several features, and it also contains the ViewModelBase. each category (i mean services, models, enums ect) should have own separated subfolder

### Assets

Here you can store things like icons images and ect

### Tests

here you should place all tests. inside there is folder [ProjectNamespace].Tests and inside of this folder there are:

- **CoreTests:** here you put tests related to things from Src/Core
- **FeaturesTests:** and here in subfolders you put tests realted to each feature (for example tests of services from Malpa feature you should place in folder FeaturesTests/MalpaTests/ServicesTests)

## ViewModels

1. ViewModels for Screens and complex components MUST extend `ViewModelBase<TState>`. Simple view models without complex state may extend `ViewModelBase`.

2. MainWindowViewModel which is "owner of routing" implements IScreen interface.

3. every other view model other than MainWindowViewModel
   
   - should implement IRoutableViewModel
   
   - should have constructor which takes IScreen arg and then assing its value to its property with name HostScreen
   
   - has property UrlPathSegment which has type String and should contains name of Screen in kebab case (for example for screen WielkaMalpa it would be "wielka-malpa")

Example view model

```csharp
public record EmployeeListState
{
    // Example state properties
    public bool IsLoading { get; init; }
}

public class EmployeeListViewModel : ViewModelBase<EmployeeListState>, IRoutableViewModel
{
    // Mandatory: Unique identifier for this view in the navigation stack
    public string? UrlPathSegment => "employee-list";

    // Mandatory: The navigation host
    public IScreen HostScreen { get; }

    // Command to navigate to the editor
    public ReactiveCommand<Unit, IRoutableViewModel> GoToEditor { get; }

    public EmployeeListViewModel(IScreen hostScreen) : base(new EmployeeListState())
    {
        HostScreen = hostScreen;

        // Navigation logic: Creating a new instance of the target ViewModel 
        // and passing the HostScreen (IScreen) to it.
        GoToEditor = ReactiveCommand.CreateFromObservable(() => 
            HostScreen.Router.Navigate.Execute(new EmployeeEditorViewModel(HostScreen))
        );
    }
}
```

## Strings

strings used in UI of app shouldn't be hardcoded in axaml or cs files. instead they should be stored in .resx files. Strings used in one fetature should be placed in file FeatureNameStrings.resx in FeatureName/Resources folder and strings used across several features should be placed in GlobalStrings.resx in Shared/Resources\

Strings used in the application shouldn't be hardcoded in .axaml or .cs files. Instead, they must be stored in .resx files.

- Strings specific to a single feature should be placed in a .resx file located at: `FeatureName/Resources/FeatureNameStrings.resx`. Note that .resx files contain ~130 lines of XML schema boilerplate, so consider splitting a .resx file into smaller, dedicated resource files when it exceeds roughly 500–600 lines (or around 80–100 localized entries).

- Strings shared across multiple features (e.g., generic buttons like Save, Cancel, Error) should be placed in: `Src/Shared/Resources/GlobalStrings.resx`.

- In .axaml files, use the `{x:Static}` markup extension to bind strings from the generated .resx classes (e.g., `Text="{x:Static res:GlobalStrings.SaveButton}"`). Do not use `{StaticResource}` or `{DynamicResource}` for localized texts.

- Internal strings that are never visible to the user (e.g., dictionary keys, cache keys, event names, configuration names and ect) shouldn't be placed in .resx files. Localizing logic-bound strings breaks the application.

- Instead, these internal strings should be defined as `const string` or `public const string`. Do not leave inline "magic strings" in the code."

- Before adding a new localized string to a feature-specific .resx file, you should check if an equivalent string already exists in `Src/Shared/Resources/GlobalStrings.resx`. If it does, reuse the global string.

- You shouldn't add new strings to `GlobalStrings.resx` unless I explicitly command you to do so. If I do not explicitly state to put it in global strings, always default to adding new strings to the active feature's local .resx file.

- To use a localized string in an .axaml file, you first declare the namespace of the .resx file at the root element using the `using:` syntax (do not use the legacy WPF `clr-namespace:` syntax).
  
  Example of correct usage:

```xml
<Window xmlns:res="using:[ProjectNamespace].Shared.Resources" ...>

<TextBlock Text="{x:Static res:GlobalStrings.SaveButtonText}" />
  </Window>
```

### resx file

resx file example

```xml
<?xml version="1.0" encoding="utf-8"?>
<root>
  <xsd:schema id="root" xmlns="" xmlns:xsd="http://www.w3.org/2001/XMLSchema" xmlns:msdata="urn:schemas-microsoft-com:xml-msdata">
    </xsd:schema>
  <resheader name="resmimetype">
    <value>text/microsoft-resx</value>
  </resheader>
  <resheader name="version">
    <value>2.0</value>
  </resheader>
  <resheader name="reader">
    <value>System.Resources.ResXResourceReader, System.Windows.Forms, ...</value>
  </resheader>
  <resheader name="writer">
    <value>System.Resources.ResXResourceWriter, System.Windows.Forms, ...</value>
  </resheader>

  <data name="AppTitle" xml:space="preserve">
    <value>[Project Name] - [App Title]</value>
    <comment>Główny tytuł okna aplikacji widoczny na pasku</comment>
  </data>

  <data name="SaveButton" xml:space="preserve">
    <value>Save</value>
  </data>

  <data name="CancelButton" xml:space="preserve">
    <value>Cancle</value>
  </data>
</root>
```

## Enums

files with enums should be stored in "Enums" folder in Core or FeatureName/Domain. 
i mean for example if we have feature Animals and we want to have enum Tygrys we should place it in Features/Animals/Domain/Enums/Tygrys.cs

## Database & Data Modeling

### Enitty framework

* we use Entity Framework Core to manage db. 
* We use SQLite as db

## Repositories

Repositories are used to data access logic. We use a contract-based approach to ensure decoupled architecture.

- **Mandatory Interfaces:** Every repository MUST have its own dedicated interface (contract) defined, and the concrete repository class MUST implement this interface.

- **Placement Restriction:** Repositories MUST NOT be placed in the `Features` folder or at the feature level.

- **Repository Contracts (Interfaces):** All repository interfaces belong to the `Core` layer and must be placed in  `Core/Domain/RepositoryContracts`

- Repository implementations should be placed in Infrastrucute
  `Infrastructure/Data/Repositories`
  
  ### Entities

- **Important:** The Repository is the *only* place where we operate on an **Entity**.

- A repository takes a model (or a primitive like `int`, `str`) as input.

- If necessary, the repository converts this input into an `Entity`.

- The `Entity` is then used for read/write operations (e.g., to a database, a file, or other storage resources).

- `Entities` are strictly meant for communication with data resources.

- **NEVER return an `Entity` from a public repository method.** If a repository needs to return data to a Service or ViewModel, it MUST convert the `Entity` into a domain model or a primitive type first. Entities can only be returned by private/internal methods within the repository itself.

### Db context

inside of file Infrastructure/Data/NameOfAppDbContext.cs there should be defined db context (so there should be class that inherits from DbContext). it should have DbSet fields.

### db file

file with db should be stored in the per-user data folder (`~/.local/share/appName` on Linux, i.e. `Environment.SpecialFolder.LocalApplicationData` + `appName`), NOT next to the executable. In release (.deb) the executable is installed into `/opt/appName`, which is root-owned and read-only for regular users, so any writable file (the db and `conf.txt`) MUST go into the per-user data folder. Use `Environment.SpecialFolder.LocalApplicationData` to resolve it.

## Dependency Injection (DI)

W aplikacji używamy DI. do zarządzania DI używamy
Microsoft.Extensions.DependencyInjection.

W folderze Infrastructure dajemy plik DependencyInjection. tam mają być Extension Methods dla IServiceCollection które mają konfigurować nasz kontener DI. i potem to ma być uruchomione w App. W di ma byc tworzony nawet MainWindow

## global configuration

we use Microsoft.Extensions.Configuration for configuration. 

Implement a robust, strongly-typed configuration system for the Avalonia UI application using the standard Microsoft.Extensions.Configuration and the Options Pattern (IOptions<T>). This decouples configuration values from the implementation logic.

Architectural Rules & Placement
Configuration Schema (POCO Class): Create a clean, property-only C# class named AppConfig.cs. Place it in the Core/Config/ directory. 

Configuration File: Store runtime values in an appsettings.json file located at the root of the executable directory.

Dependency Injection: Register the configuration into the DI container during application startup.

### Global Configuration:

All application-wide constants, configuration settings (e.g., database URLs, API endpoints), and global flags MUST be stored in `appsettings.json`. Avoid hardcoding these values directly in the implementation classes.

## Local Config & Data Directories (`config/` and `data/`)

- **`config/` (Local Configuration & Secrets):** Store local configuration files, API keys, tokens, and credentials in `config/` inside `project/`. Never hardcode secrets or commit them to tracked source folders.
- **`data/` (Local Data & Runtime State):** Store local databases, caches, knowledge files, and agent-generated runtime data in `data/` inside `project/` instead of scattering them across source folders.
- **Gitignore Policy:** Keep the contents of both directories ignored in `project/.gitignore` while preserving the empty folders via `.gitkeep` (`config/*`, `!config/.gitkeep`, `data/*`, `!data/.gitkeep`).
