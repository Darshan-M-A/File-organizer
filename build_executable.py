"""
Build script for creating executable files using PyInstaller
Supports Windows (.exe), macOS (.app), and Linux
"""

import os
import sys
import shutil
import subprocess
from pathlib import Path
import platform

class ExecutableBuilder:
    """Handles building executables for different platforms"""
    
    def __init__(self):
        self.platform = platform.system().lower()
        self.project_root = Path(__file__).parent
        self.dist_dir = self.project_root / "dist"
        self.build_dir = self.project_root / "build"
        self.spec_file = self.project_root / "file_organizer_pro.spec"
        
    def clean_build_dirs(self):
        """Clean build and dist directories"""
        print("🧹 Cleaning build directories...")
        
        for directory in [self.dist_dir, self.build_dir]:
            if directory.exists():
                shutil.rmtree(directory)
                print(f"   Removed {directory}")
        
        if self.spec_file.exists():
            self.spec_file.unlink()
            print(f"   Removed {self.spec_file}")
    
    def install_pyinstaller(self):
        """Install PyInstaller if not already installed"""
        try:
            import PyInstaller
            print("✅ PyInstaller is already installed")
        except ImportError:
            print("📦 Installing PyInstaller...")
            subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])
            print("✅ PyInstaller installed successfully")
    
    def create_spec_file(self):
        """Create PyInstaller spec file"""
        print("📝 Creating PyInstaller spec file...")
        
        spec_content = f'''# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

a = Analysis(
    ['main.py'],
    pathex=[r'{self.project_root}'],
    binaries=[],
    datas=[
        ('config', 'config'),
        ('gui', 'gui'),
        ('core', 'core'),
        ('utils', 'utils'),
        ('cloud', 'cloud'),
        ('requirements.txt', '.'),
        ('README.md', '.'),
    ],
    hiddenimports=[
        'PIL._tkinter_finder',
        'tkinter',
        'tkinter.ttk',
        'sqlite3',
        'schedule',
        'watchdog',
        'watchdog.observers',
        'watchdog.events',
        'hashlib',
        'json',
        'threading',
        'pathlib',
        'datetime',
    ],
    hookspath=[],
    hooksconfig={{}},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='FileOrganizerPro',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console={True if self.platform == 'linux' else False},
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=r'{self.get_icon_path()}',
)

{f'app = BUNDLE(exe, name="FileOrganizerPro.app", icon=r"{self.get_icon_path()}", bundle_identifier="com.fileorganizerpro.app")' if self.platform == 'darwin' else ''}
'''
        
        with open(self.spec_file, 'w') as f:
            f.write(spec_content)
        
        print(f"✅ Created spec file: {self.spec_file}")
    
    def get_icon_path(self):
        """Get appropriate icon path for platform"""
        icons_dir = self.project_root / "assets" / "icons"
        
        if self.platform == "windows":
            return str(icons_dir / "app.ico")
        elif self.platform == "darwin":
            return str(icons_dir / "app.icns")
        else:
            return str(icons_dir / "app.png")
    
    def create_default_icon(self):
        """Create a simple default icon if none exists"""
        icons_dir = self.project_root / "assets" / "icons"
        icons_dir.mkdir(parents=True, exist_ok=True)
        
        # This would create a simple icon - for now just create placeholder files
        icon_files = ["app.ico", "app.icns", "app.png"]
        for icon_file in icon_files:
            icon_path = icons_dir / icon_file
            if not icon_path.exists():
                icon_path.write_text("# Placeholder icon file")
    
    def build_executable(self):
        """Build the executable using PyInstaller"""
        print(f"🔨 Building executable for {self.platform}...")
        
        try:
            # Run PyInstaller
            cmd = [
                "pyinstaller",
                "--clean",
                "--onefile",
                str(self.spec_file)
            ]
            
            print(f"   Running: {' '.join(cmd)}")
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            if result.returncode == 0:
                print("✅ Build completed successfully!")
                self._show_output_info()
            else:
                print("❌ Build failed!")
                print("STDOUT:", result.stdout)
                print("STDERR:", result.stderr)
                return False
                
        except subprocess.CalledProcessError as e:
            print(f"❌ Build failed with error: {e}")
            return False
        except FileNotFoundError:
            print("❌ PyInstaller not found. Please install it first.")
            return False
        
        return True
    
    def _show_output_info(self):
        """Show information about the built executable"""
        print(f"\n📂 Build output location: {self.dist_dir}")
        
        if self.dist_dir.exists():
            files = list(self.dist_dir.iterdir())
            print("   Built files:")
            for file_path in files:
                size = file_path.stat().st_size / (1024 * 1024)  # MB
                print(f"   📁 {file_path.name} ({size:.1f} MB)")
        
        print(f"\n🚀 Executable is ready for distribution!")
        
        # Platform-specific instructions
        if self.platform == "windows":
            print("   Windows: Distribute the .exe file")
        elif self.platform == "darwin":
            print("   macOS: Distribute the .app bundle")
            print("   Note: You may need to sign the app for distribution")
        else:
            print("   Linux: Distribute the executable file")
            print("   Make sure target systems have required libraries")
    
    def create_installer(self):
        """Create platform-specific installer"""
        print(f"📦 Creating installer for {self.platform}...")
        
        if self.platform == "windows":
            self._create_windows_installer()
        elif self.platform == "darwin":
            self._create_macos_installer()
        else:
            self._create_linux_package()
    
    def _create_windows_installer(self):
        """Create Windows installer using NSIS (if available)"""
        try:
            # Check if NSIS is available
            subprocess.run(["makensis", "/VERSION"], capture_output=True, check=True)
            
            # Create NSIS script
            nsis_script = self._create_nsis_script()
            nsis_file = self.project_root / "installer.nsi"
            
            with open(nsis_file, 'w') as f:
                f.write(nsis_script)
            
            # Build installer
            subprocess.run(["makensis", str(nsis_file)], check=True)
            print("✅ Windows installer created successfully!")
            
        except (subprocess.CalledProcessError, FileNotFoundError):
            print("⚠️  NSIS not found. Skipping installer creation.")
            print("   You can manually create an installer or distribute the .exe file")
    
    def _create_nsis_script(self):
        """Create NSIS installer script"""
        return '''
!define APPNAME "File Organizer Pro"
!define COMPANYNAME "File Organizer Pro Team"
!define DESCRIPTION "Professional file organization tool"
!define VERSIONMAJOR 1
!define VERSIONMINOR 0
!define VERSIONBUILD 0

!define HELPURL "https://github.com/fileorganizerpro/file-organizer-pro"
!define UPDATEURL "https://github.com/fileorganizerpro/file-organizer-pro/releases"
!define ABOUTURL "https://github.com/fileorganizerpro/file-organizer-pro"

!define INSTALLSIZE 50000

RequestExecutionLevel admin

InstallDir "$PROGRAMFILES\\${APPNAME}"

Name "${APPNAME}"
Icon "assets\\icons\\app.ico"
outFile "FileOrganizerPro-Setup.exe"

!include LogicLib.nsh

page components
page directory
page instfiles

!macro VerifyUserIsAdmin
UserInfo::GetAccountType
pop $0
${If} $0 != "admin"
        messageBox mb_iconstop "Administrator rights required!"
        setErrorLevel 740
        quit
${EndIf}
!macroend

function .onInit
        setShellVarContext all
        !insertmacro VerifyUserIsAdmin
functionEnd

section "install"
        setOutPath $INSTDIR
        file "dist\\FileOrganizerPro.exe"
        file /r "assets"
        
        writeUninstaller "$INSTDIR\\uninstall.exe"
        
        createDirectory "$SMPROGRAMS\\${APPNAME}"
        createShortCut "$SMPROGRAMS\\${APPNAME}\\${APPNAME}.lnk" "$INSTDIR\\FileOrganizerPro.exe"
        createShortCut "$DESKTOP\\${APPNAME}.lnk" "$INSTDIR\\FileOrganizerPro.exe"
        
        WriteRegStr HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\${APPNAME}" "DisplayName" "${APPNAME}"
        WriteRegStr HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\${APPNAME}" "UninstallString" "$\\"$INSTDIR\\uninstall.exe$\\""
        WriteRegStr HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\${APPNAME}" "QuietUninstallString" "$\\"$INSTDIR\\uninstall.exe$\\" /S"
        WriteRegStr HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\${APPNAME}" "InstallLocation" "$\\"$INSTDIR$\\""
        WriteRegStr HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\${APPNAME}" "DisplayIcon" "$\\"$INSTDIR\\FileOrganizerPro.exe$\\""
        WriteRegStr HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\${APPNAME}" "Publisher" "${COMPANYNAME}"
        WriteRegStr HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\${APPNAME}" "HelpLink" "${HELPURL}"
        WriteRegStr HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\${APPNAME}" "URLUpdateInfo" "${UPDATEURL}"
        WriteRegStr HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\${APPNAME}" "URLInfoAbout" "${ABOUTURL}"
        WriteRegStr HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\${APPNAME}" "DisplayVersion" "${VERSIONMAJOR}.${VERSIONMINOR}.${VERSIONBUILD}"
        WriteRegDWORD HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\${APPNAME}" "VersionMajor" ${VERSIONMAJOR}
        WriteRegDWORD HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\${APPNAME}" "VersionMinor" ${VERSIONMINOR}
        WriteRegDWORD HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\${APPNAME}" "NoModify" 1
        WriteRegDWORD HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\${APPNAME}" "NoRepair" 1
        WriteRegDWORD HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\${APPNAME}" "EstimatedSize" ${INSTALLSIZE}
sectionEnd

section "uninstall"
        delete "$INSTDIR\\FileOrganizerPro.exe"
        delete "$INSTDIR\\uninstall.exe"
        rmDir /r "$INSTDIR\\assets"
        rmDir "$INSTDIR"
        
        delete "$SMPROGRAMS\\${APPNAME}\\${APPNAME}.lnk"
        rmDir "$SMPROGRAMS\\${APPNAME}"
        delete "$DESKTOP\\${APPNAME}.lnk"
        
        DeleteRegKey HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\${APPNAME}"
sectionEnd
'''
    
    def _create_macos_installer(self):
        """Create macOS installer/DMG"""
        print("⚠️  macOS installer creation not implemented in this script.")
        print("   You can use tools like create-dmg or manually create a DMG")
    
    def _create_linux_package(self):
        """Create Linux package (DEB/RPM)"""
        print("⚠️  Linux package creation not implemented in this script.")
        print("   You can use tools like fpm or manually create packages")
    
    def run_build_process(self, create_installer=False):
        """Run the complete build process"""
        print("🚀 Starting File Organizer Pro build process...\n")
        
        # Step 1: Clean
        self.clean_build_dirs()
        
        # Step 2: Install PyInstaller
        self.install_pyinstaller()
        
        # Step 3: Create default icon
        self.create_default_icon()
        
        # Step 4: Create spec file
        self.create_spec_file()
        
        # Step 5: Build executable
        if self.build_executable():
            # Step 6: Create installer (optional)
            if create_installer:
                self.create_installer()
            
            print(f"\n🎉 Build process completed successfully!")
            return True
        else:
            print(f"\n💥 Build process failed!")
            return False

def main():
    """Main function"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Build File Organizer Pro executable")
    parser.add_argument("--installer", action="store_true", help="Create installer package")
    parser.add_argument("--clean", action="store_true", help="Clean build directories only")
    
    args = parser.parse_args()
    
    builder = ExecutableBuilder()
    
    if args.clean:
        builder.clean_build_dirs()
        print("✅ Clean completed")
        return
    
    success = builder.run_build_process(create_installer=args.installer)
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()