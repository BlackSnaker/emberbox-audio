#import <Cocoa/Cocoa.h>
#import <objc/runtime.h>

// GTK owns NSApplication. Keep its delegate and install only missing Dock hooks.
static void (*dispatchAction)(int);
static NSMenu *dock;
@interface EmberCommands : NSObject
@end
@implementation EmberCommands
- (void)performCommand:(NSMenuItem *)item { dispatchAction((int)item.tag); }
- (NSMenu *)applicationDockMenu:(NSApplication *)app { return dock; }
- (BOOL)applicationShouldHandleReopen:(NSApplication *)app hasVisibleWindows:(BOOL)visible {
    if (!visible) dispatchAction(0);
    return YES;
}
@end
static EmberCommands *commands;
void ember_menu(void (*callback)(int), const char *path, int russian) {
    dispatchAction = callback;
    commands = [EmberCommands new];
    NSApp.applicationIconImage = [[NSImage alloc] initWithContentsOfFile:@(path)];
    NSArray *titles = russian ? @[@"Показать плеер", @"Скрыть плеер", @"Закрыть плеер", @"Комната прослушивания", @"Аккаунты и вход"] :
        @[@"Show player", @"Hide player", @"Close player", @"Listening room", @"Accounts"];
    NSArray *keys = @[@"", @"h", @"q", @"f", @""];
    NSMenu *menu = [[NSMenu alloc] initWithTitle:@"Ember"];
    dock = [[NSMenu alloc] initWithTitle:@"Ember"];
    for (NSNumber *number in @[@0,@1,@3,@4,@2]) {
        NSInteger tag = number.integerValue;
        NSMenuItem *item = [menu addItemWithTitle:titles[tag] action:@selector(performCommand:) keyEquivalent:keys[tag]];
        item.target = commands;
        item.tag = tag;
        if (tag == 3) item.keyEquivalentModifierMask = NSEventModifierFlagCommand | NSEventModifierFlagControl;
        if (tag <= 2) [dock addItem:[item copy]];
    }
    NSMenu *bar = NSApp.mainMenu ?: [NSMenu new];
    if (!bar.numberOfItems) [bar addItem:[NSMenuItem new]];
    [bar itemAtIndex:0].submenu = menu;
    NSApp.mainMenu = bar;
    if (!NSApp.delegate) NSApp.delegate = (id)commands;
    else {
        for (NSString *name in @[@"applicationDockMenu:", @"applicationShouldHandleReopen:hasVisibleWindows:"]) {
            SEL sel = NSSelectorFromString(name);
            Method m = class_getInstanceMethod(EmberCommands.class,sel);
            class_addMethod([NSApp.delegate class],sel,method_getImplementation(m),method_getTypeEncoding(m));
        }
    }
}
