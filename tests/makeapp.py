"""Builds the made-up Garden Notes app into a folder."""
import pathlib, plistlib, subprocess, sys
def make(folder, source='tests/fakeapp.swift'):
    app = pathlib.Path(folder).resolve() / 'Garden Notes.app'; (app / 'Contents/MacOS').mkdir(parents=True)
    (app / 'Contents/Info.plist').write_bytes(plistlib.dumps(dict(CFBundleExecutable='Garden Notes', CFBundleIdentifier='example.garden.notes', CFBundleName='Garden Notes', CFBundlePackageType='APPL', LSMinimumSystemVersion='14.0')))
    subprocess.run(['swiftc', '-swift-version', '5', source, '-o', app / 'Contents/MacOS/Garden Notes'], check=True, stderr=subprocess.DEVNULL); subprocess.run(['codesign', '--force', '--sign', '-', app], check=True, capture_output=True)
    return dict(name='Garden Notes', bundle='example.garden.notes', path=str(app), pid=0)
