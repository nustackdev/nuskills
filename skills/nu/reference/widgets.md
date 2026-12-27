# Widgets

Open this to pick what draws something, on a page or in a cell. All are in `nustd.ui`. How to use one: `python -c "from nustd import ui; help(ui.TimelineRef)"`.

| For | Widgets |
| --- | --- |
| text | `MarkdownRef`, `TextRef`, `HeadingRef`, `CodeRef`, `LinkRef`, `PageLinkRef`, `RelativeTimeRef` |
| one number or state | `StatRef`, `GaugeRef`, `ProgressRef`, `BadgeRef`, `StatusPillRef`, `StatusDotRef`, `StatusSquaresRef`, `AlertRef` |
| data | `DataTableRef` (sort, select, edit), `TreeRef`, `JsonViewRef`, `TimelineRef`, `WaterfallRef`, `CalendarHeatmapRef` |
| charts | `LineChart`, `AreaChart`, `BarChart`, `ScatterChart`, `PieChart`, `Histogram`, `HeatmapChart`, `BoxplotChart`, `RadarChart`, `GaugeChart`, `FunnelChart`, `SankeyChart`, `TreemapChart`, `SunburstChart`, `CandlestickChart`, `Sparkline` |
| typing | `InputRef`, `TextAreaRef`, `NumberInputRef`, `InlineEditRef`, `AutocompleteRef`, `TagInputRef` |
| choosing | `SelectRef`, `MultiSelectRef`, `RadioGroupRef`, `CheckboxGroupRef`, `SegmentedControlRef`, `CheckboxRef`, `SwitchRef`, `ToggleRef`, `SliderRef`, `RangeSliderRef`, `ColorPickerRef`, `IconPickerRef` |
| dates | `DatePickerRef`, `DateRangePickerRef`, `TimePickerRef`, `DateTimePickerRef` |
| acting | `ButtonRef`, `NavLinkRef` |
| pictures, sound, files | `ImageRef`, `VideoRef`, `AudioRef`, `FileRef`, `AvatarRef`, `IconRef` |
| getting them from a person | `UploadFileRef`, `UploadFilesRef`, `CameraCaptureRef`, `MicCaptureRef`, `SketchBoardRef` |
| nothing to show yet | `EmptyStateRef`, `SkeletonRef`, `SpinnerRef` |
| arranging, subclass these | `Column`, `Row`, `Grid`, `Card`, `PageSection`, `Tabs`, `Accordion`, `Collapsible`, `Form`, `Field`, `Fieldset`, `Dialog`, `Drawer`, `Popover`, `Quote`, `List`, `Table` |

`MarkdownRef`, `CodeRef` and `TreeRef` can be edited too.

## Draw anything

When none of these fit, two take whatever you give them.

**`Chart` draws any [ECharts](https://echarts.apache.org) option:** a network, a map of points, a calendar, several charts in one. It stays part of the program: `set`, `merge` and `append` change it, and `on_click()` says what was clicked, `ev["name"]`. On every chart, `set` keeps a series you leave out: to drop one, `chart.erase() >> chart.init() >> chart.set(data)`.

```python
import nu
from nustd import ui

FOOD = {
    "series": [
        {
            "type": "graph",
            "layout": "force",
            "label": {"show": True},
            "force": {"repulsion": 200},
            "data": [{"name": "fox"}, {"name": "hare"}, {"name": "grass"}],
            "links": [{"source": "fox", "target": "hare"}, {"source": "hare", "target": "grass"}],
        }
    ]
}

class Home(ui.Container):
    web = ui.Chart.slot(option=FOOD, height=300)
    said = ui.TextRef.slot()

class App(nu.Shape):
    home = Home.slot(max_width="panel")

home = App.home
program = ui.boot(home) >> nu.ReactEvery(
    home.web.on_click(), lambda ev: home.said.set("You picked " + nu.Str(ev["name"]))
)

def out():
    return ui.serve(program, open_browser=False)
```

**`HtmlRef` shows any HTML page:** your own CSS and scripts, canvas, SVG, WebGL, a library from the web. Good for a simulation, an animation, a 3D view, a drawing. It is a page inside the page, and it goes one way:

- What a person does in it stays in it. The program hears nothing, and the frame has no access to the page around it or to browser storage.
- To show data, put it in the HTML: `home.view.set(nu.Str(TEMPLATE).format_map(nu.Dict.of(level=level)))`. Write braces that belong to CSS or a script as `{{` and `}}`.
- Each `set` loads it again from the start. So set it when the data changes, not on every tick.

If the program has to react, use `Chart`, or put real inputs beside the frame.
