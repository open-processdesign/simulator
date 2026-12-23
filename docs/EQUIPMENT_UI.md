# Equipment workspace review

CHEMCAD groups UnitOps in palettes. Aspen Plus combines a ribbon with a collapsible navigator and tabbed forms. OPD keeps its searchable palette and explorer together at left, the flowsheet in the middle, inputs and results at right and run messages below. Preserve the existing warm neutral surfaces, dark title bar, accent and phase colours. See [the earlier comparison](UI_STUDY.md).

Single click selects. Right click offers local commands. Double click opens the unit-specific input form in place. Show a compact action strip for discoverability. Keep read-only cases inspectable.

References by topic: [CHEMCAD guide](https://chemstations.com/hubfs/Datacor-Chemstations/PDF/CHEMCAD_User_Guide.pdf), [Aspen Plus Jump Start](https://www.iitg.ac.in/tamalb/documents/introtoaspen.pdf), [Windows controls](https://learn.microsoft.com/en-us/windows/apps/design/controls/index), [ARIA patterns](https://www.w3.org/WAI/ARIA/apg/patterns/), [CSS](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties), [React Flow](https://reactflow.dev/examples/interaction/context-menu).

Design recommendations by term. These are not claims of feature availability in either product or OPD.

## Layout

| Term | OPD use |
|---|---|
| Header | Frame the current case |
| Wrapper | Frame the current case |
| Container | Frame the current case |
| Main Content | Frame the current case |
| Section | Frame the current case |
| Content Area | Frame the current case |
| Workspace | Frame the current case |
| Canvas | Reserve drawing space |
| Viewport | Reserve drawing space |
| Split Panel | Reserve drawing space |
| Sidebar | Reserve drawing space |
| Panel | Reserve drawing space |
| Grid | Align forms and results |
| Row | Align forms and results |
| Column | Align forms and results |
| Footer | Status only |
| Hero Section | Outside editor |
| Dashboard | Open processes with component method, equipment counts and run status |

## Bars

| Term | OPD use |
|---|---|
| Title Bar | Case and view switching |
| Navigation Bar (Navbar) | Case and view switching |
| Top Bar | Case and view switching |
| Tab Bar | Case and view switching |
| App Bar | Case and view switching |
| Command Bar | Group run and display commands |
| Action Bar | Group run and display commands |
| Toolbar | Group run and display commands |
| Ribbon | Group run and display commands |
| Quick Access Toolbar | Group run and display commands |
| Side Bar (Sidebar) | Palette lookup |
| Search Bar | Palette lookup |
| Filter Bar | Palette lookup |
| Bottom Bar | Run feedback |
| Status Bar | Run feedback |
| Progress Bar | Run feedback |
| Notification Bar | Run feedback |
| Scrollbar | Overflow on demand |
| Horizontal Scrollbar | Overflow on demand |
| Vertical Scrollbar | Overflow on demand |
| Floating Toolbar | Selected equipment only |
| Contextual Toolbar | Selected equipment only |
| Menu Bar | Avoid duplicate navigation |
| Address Bar | Avoid duplicate navigation |
| Announcement Bar | Avoid duplicate navigation |
| Breadcrumb Bar | Avoid duplicate navigation |
| Utility Bar | Avoid duplicate navigation |

## Navigation

| Term | OPD use |
|---|---|
| Tabs | Switch workspace or inspector |
| Vertical Tabs | Switch workspace or inspector |
| Back Button | Switch workspace or inspector |
| Tree View | Inspect the case hierarchy |
| Accordion | Inspect the case hierarchy |
| Collapsible Menu | Inspect the case hierarchy |
| Context Menu | Unit actions at pointer |
| Floating Menu | Unit actions at pointer |
| Dropdown Menu | Group secondary actions |
| Submenu | Group secondary actions |
| Flyout Menu | Group secondary actions |
| Hamburger Menu | Consider for narrow screens |
| Navigation Drawer | Consider for narrow screens |
| Pagination | Six cases per page in the process library |
| Anchor Link | Long reports only |
| Breadcrumbs | Long reports only |
| Mega Menu | Defer until needed |
| Stepper | Defer until needed |
| Command Palette | Ctrl+K to find commands, views, equipment and streams |
| Sitemap | Defer until needed |

## Buttons

| Term | OPD use |
|---|---|
| Primary Button | Run or commit |
| Submit Button | Run or commit |
| Secondary Button | Less prominent alternatives |
| Tertiary Button | Less prominent alternatives |
| Text Button | Less prominent alternatives |
| Outline Button | Less prominent alternatives |
| Ghost Button | Less prominent alternatives |
| Icon Button | Compact named actions |
| Close Button | Compact named actions |
| Button Group | Compact named actions |
| Toggle Button | Persistent choice |
| Radio Button | Persistent choice |
| Split Button | Multiple export formats |
| Dropdown Button | Multiple export formats |
| Reset Button | Avoid accidental changes or overlap |
| Floating Action Button (FAB) | Avoid accidental changes or overlap |
| Call-to-Action Button (CTA) | Avoid accidental changes or overlap |

## Inputs

| Term | OPD use |
|---|---|
| Form | Label and explain units |
| Label | Label and explain units |
| Placeholder | Label and explain units |
| Helper Text | Label and explain units |
| Input Field | Case names and notes |
| Text Field | Case names and notes |
| Text Area | Case names and notes |
| Number Input | Exact specifications |
| Spin Box | Exact specifications |
| Search Field | Find components |
| Autocomplete | Find components |
| Combo Box | Find components |
| Multi-Select | Open selected examples as independent processes |
| Dropdown List | Choose method |
| Select Box | Choose method |
| Checkbox | Display options |
| Toggle Switch | Display options |
| File Upload | Import cases |
| Drag and Drop Zone | Import cases |
| Slider | Limit equipment count when browsing examples |
| Range Slider | Avoid for exact values |
| Password Field | Outside current workflow |
| Date Picker | Outside current workflow |
| Time Picker | Outside current workflow |
| Color Picker | Outside current workflow |

## Overlays

| Term | OPD use |
|---|---|
| Popover | Local actions and hints |
| Tooltip | Local actions and hints |
| Floating Panel | Local actions and hints |
| Confirmation Dialog | Guard irreversible operations |
| Dialog Box | Guard irreversible operations |
| Modal | Guard irreversible operations |
| Backdrop | Guard irreversible operations |
| Toast Notification | Brief nonblocking feedback |
| Snackbar | Brief nonblocking feedback |
| Alert Box | Important failure |
| Drawer | Compact screen option |
| Bottom Sheet | Compact screen option |
| Popup | Avoid hiding drawing |
| Lightbox | Avoid hiding drawing |

## Content

| Term | OPD use |
|---|---|
| Card | Equipment tile |
| Thumbnail | Equipment tile |
| Icon | Equipment tile |
| Logo | Case identity |
| Badge | Short state cues |
| Tag | Short state cues |
| Chip | Short state cues |
| Divider | Group commands |
| Separator | Group commands |
| List | Explore objects |
| List Item | Explore objects |
| Table | Compare streams |
| Data Grid | Compare streams |
| Chart | Analysis and phases |
| Graph | Analysis and phases |
| Legend | Analysis and phases |
| Widget | Outside drawing workflow |
| Banner | Outside drawing workflow |
| Carousel | Outside drawing workflow |
| Slider | Outside drawing workflow |
| Image Gallery | Outside drawing workflow |
| Avatar | Outside drawing workflow |
| Timeline | Outside drawing workflow |
| Feed | Outside drawing workflow |

## Feedback

| Term | OPD use |
|---|---|
| Loading Spinner | Show ongoing work |
| Loading Indicator | Show ongoing work |
| Progress Indicator | Show ongoing work |
| Loading State | Show ongoing work |
| Status Indicator | Keep status readable |
| Notification | Keep status readable |
| Information Message | Keep status readable |
| Success Message | Keep status readable |
| Warning Message | Explain corrective action |
| Error Message | Explain corrective action |
| Error State | Explain corrective action |
| Empty State | Explain missing content or permissions |
| Disabled State | Explain missing content or permissions |
| Skeleton Loader | Defer for local data |

## Design

| Term | OPD use |
|---|---|
| Background | Use OPD tokens |
| Foreground | Use OPD tokens |
| Border | Use OPD tokens |
| Border Radius | Use OPD tokens |
| Outline | Use OPD tokens |
| Color Palette | Use OPD tokens |
| Box Shadow | Reserve shadow for menus |
| Drop Shadow | Reserve shadow for menus |
| Elevation | Reserve shadow for menus |
| Z-Index | Reserve shadow for menus |
| Opacity | Preserve readability |
| Transparency | Preserve readability |
| Padding | Align on four pixel rhythm |
| Margin | Align on four pixel rhythm |
| Gap | Align on four pixel rhythm |
| Alignment | Align on four pixel rhythm |
| Spacing | Align on four pixel rhythm |
| Whitespace | Align on four pixel rhythm |
| Typography | Readable numeric labels |
| Font Size | Readable numeric labels |
| Font Weight | Readable numeric labels |
| Line Height | Readable numeric labels |
| Letter Spacing | Readable numeric labels |
| Aspect Ratio | Preserve symbols |
| Inner Shadow | Avoid ornamental effects |
| Gradient | Avoid ornamental effects |
| Blur | Avoid ornamental effects |
| Backdrop Blur | Avoid ornamental effects |

## Interaction

| Term | OPD use |
|---|---|
| Hover | Distinguish keyboard and pointer state |
| Active | Distinguish keyboard and pointer state |
| Focus | Distinguish keyboard and pointer state |
| Selected | Distinguish keyboard and pointer state |
| Pressed | Distinguish keyboard and pointer state |
| Disabled | Distinguish keyboard and pointer state |
| Expanded | Manage panels |
| Collapsed | Manage panels |
| Resize | Manage panels |
| Scroll | Manage panels |
| Drag and Drop | Place units |
| Snap | Place units |
| Zoom In | Navigate drawing |
| Zoom Out | Navigate drawing |
| Pan | Navigate drawing |
| Transition | Respect reduced motion |
| Animation | Respect reduced motion |
| Microinteraction | Respect reduced motion |
| Fade In | Respect reduced motion |
| Fade Out | Respect reduced motion |
| Ripple Effect | Skip decorative motion |

## Engineering

| Term | OPD use |
|---|---|
| Application Shell | Keep case commands visible |
| Main Toolbar | Keep case commands visible |
| Ribbon Toolbar | Keep case commands visible |
| Simulation Controls | Keep case commands visible |
| Workspace Tabs | Keep case commands visible |
| Status Bar | Keep case commands visible |
| Component Palette | Find and place equipment |
| Equipment Palette | Find and place equipment |
| Toolbox | Find and place equipment |
| Object Explorer | Locate existing items |
| Project Explorer | Locate existing items |
| Properties Panel | One inspector for inputs and results |
| Property Inspector | One inspector for inputs and results |
| Configuration Panel | One inspector for inputs and results |
| Inspector Panel | One inspector for inputs and results |
| Resizable Panel | Adjust space |
| Collapsible Sidebar | Adjust space |
| Splitter | Adjust space |
| Resize Handle | Adjust space |
| Flowsheet Canvas | Drawing surface |
| Infinite Canvas | Drawing surface |
| Drawing Area | Drawing surface |
| Grid Overlay | Drawing surface |
| Zoom Controls | Drawing surface |
| Selection Box | Selection geometry |
| Bounding Box | Selection geometry |
| Connection Port | Connect process objects |
| Connector | Connect process objects |
| Node | Connect process objects |
| Edge | Connect process objects |
| Stream Label | Connect process objects |
| Context Menu | Target a single unit |
| Results Panel | Diagnose runs below canvas |
| Output Console | Diagnose runs below canvas |
| Error Log | Diagnose runs below canvas |
| Message Log | Diagnose runs below canvas |
| Dockable Panel | Move case data above or below the canvas |
| Snap to Grid | Optional 16-unit alignment |
| Minimap | Pan and zoom large diagrams |
| Debug Console | Inspect engine version, issues and available calculation traces in Diagnostics |
| Document Tabs | Separate history, selection and run state for each process. Drag multiple files onto the tab strip. |
