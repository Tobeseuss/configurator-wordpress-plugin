<?php
/**
 * کلاینت تلنت مینیمال برای CLI هوآوی (WAP / SU_WAP / شل BusyBox).
 *
 * منطق بر پایه ابزار تست research/wapcli.py که روی HG8120C واقعی راستی‌آزمایی شد:
 * پاسخ به مذاکرات IAC (رد همه گزینه‌ها)، لاگین مرحله‌ای، خواندن تا پرامپت.
 *
 * @package configrator
 */

if ( ! defined( 'ABSPATH' ) ) {
	exit;
}

class Configrator_Telnet_Client {

	const IAC  = 255;
	const DONT = 254;
	const DO   = 253;
	const WONT = 252;
	const WILL = 251;
	const SB   = 250;
	const SE   = 240;

	/** @var resource|null */
	private $stream;

	/** @var string */
	private $host;

	/** @var int */
	private $port;

	/** @var string بایت‌های تجزیه‌نشده (دنباله IAC ناقص) */
	private $carry = '';

	/** @var array پرامپت‌های شناخته‌شده */
	private $prompts = array(
		'WAP(Dopra Linux) #',
		'WAP(DOPRA Linux) #',
		'SU_WAP>',
		'WAP>',
		'WAP(DOPRA)>',
		'Login:',
		'login:',
		'Password:',
		'password:',
	);

	/** @var string آخرین داده خام دریافتی (دیباگ) */
	private $last_raw = '';

	/** @var string شناسه لاگر فعال (اختیاری) */
	private $log_id = '';

	/**
	 * اتصال به لاگر عملیات (مکالمه تلنت در فایل لاگ ثبت می‌شود).
	 *
	 * @param string $log_id شناسه لاگ.
	 */
	public function set_logger( $log_id ) {
		$this->log_id = (string) $log_id;
	}

	public function __construct( $host, $port = 23 ) {
		$this->host = $host;
		$this->port = (int) $port;
	}

	/**
	 * اتصال به مودم.
	 *
	 * @param float $timeout ثانیه.
	 * @throws RuntimeException در صورت عدم اتصال.
	 */
	public function connect( $timeout = 10.0 ) {
		$errno  = 0;
		$errstr = '';
		// timeout اتصال؛ بعداً استریم را non-blocking با انتظار دستی می‌خوانیم.
		$sock = @fsockopen( $this->host, $this->port, $errno, $errstr, $timeout );
		if ( ! $sock ) {
			throw new RuntimeException( "telnet connect failed ({$errno}): {$errstr}" );
		}
		stream_set_timeout( $sock, 0, 250000 ); // 250ms هر recv؛ حلقه‌های read تا سقف مهلت خودشان تکرار می‌شوند.
		$this->stream = $sock;
	}

	public function is_connected() {
		return is_resource( $this->stream );
	}

	/**
	 * بستن اتصال.
	 */
	public function close() {
		if ( is_resource( $this->stream ) ) {
			fclose( $this->stream );
			$this->stream = null;
		}
	}

	public function __destruct() {
		$this->close();
	}

	/**
	 * خواندن داده برای مدت مشخص و حذف/پاسخ دنباله‌های IAC.
	 *
	 * @param float $total_seconds کل زمان انتظار.
	 * @param float $idle_gap پایان زودهنگام پس از این سکوت (وقتی داده‌ای آمده).
	 * @return string متن پاک‌سازی‌شده.
	 */
	public function read( $total_seconds = 2.0, $idle_gap = 0.6 ) {
		if ( ! $this->is_connected() ) {
			return '';
		}
		$this->last_raw = '';
		$start          = microtime( true );
		$last_data      = microtime( true );
		$got_any        = false;
		while ( true ) {
			$now = microtime( true );
			if ( $now - $start >= $total_seconds ) {
				break;
			}
			if ( $got_any && ( $now - $last_data ) >= $idle_gap ) {
				break;
			}
			$chunk = fread( $this->stream, 8192 );
			if ( false === $chunk || '' === $chunk ) {
				$meta = stream_get_meta_data( $this->stream );
				if ( ! empty( $meta['eof'] ) ) {
					$this->stream = null; // اتصال بسته شد (مثلاً پس از reboot).
					break;
				}
				usleep( 50000 );
				continue;
			}
			$got_any    = true;
			$last_data  = microtime( true );
			$this->last_raw .= $chunk;
		}
		$clean = $this->negotiate( $this->last_raw );
		if ( '' !== $clean && '' !== $this->log_id ) {
			Configrator_Logger::add( $this->log_id, '<RX ' . mb_substr( $clean, 0, 1200 ), 'rx' );
		}
		return $clean;
	}

	/**
	 * خواندن تا رسیدن به یکی از الگوها.
	 *
	 * @param array $patterns رشته‌های نشانه.
	 * @param float $timeout  سقف مهلت.
	 * @return array [متن, الگوی یافت‌شده یا null]
	 */
	public function read_until( $patterns, $timeout = 12.0 ) {
		$end  = microtime( true ) + $timeout;
		$acc  = '';
		while ( microtime( true ) < $end ) {
			$acc .= $this->read( 0.8, 0.5 );
			foreach ( $patterns as $p ) {
				if ( false !== strpos( $acc, $p ) ) {
					return array( $acc, $p );
				}
			}
		}
		return array( $acc, null );
	}

	/**
	 * ارسال یک خط (CRLF خودکار).
	 *
	 * @param string $line خط فرمان.
	 */
	public function send_line( $line = '' ) {
		if ( ! $this->is_connected() ) {
			throw new RuntimeException( 'telnet: not connected' );
		}
		if ( '' !== $this->log_id ) {
			Configrator_Logger::add( $this->log_id, 'TX> ' . $line, 'tx' );
		}
		fwrite( $this->stream, $line . "\r\n" );
	}

	/**
	 * تجزیه و پاسخ به دنباله‌های telnet IAC.
	 *
	 * @param string $data داده خام.
	 * @return string داده پاک‌شده.
	 */
	private function negotiate( $data ) {
		$data = $this->carry . $data;
		$this->carry = '';
		$out         = '';
		$replies     = '';
		$i           = 0;
		$n           = strlen( $data );
		while ( $i < $n ) {
			$b = ord( $data[ $i ] );
			if ( self::IAC !== $b ) {
				$out .= $data[ $i ];
				$i++;
				continue;
			}
			if ( $i + 1 >= $n ) {
				$this->carry = substr( $data, $i ); // دنباله ناقص تا فراخوانی بعدی.
				break;
			}
			$c = ord( $data[ $i + 1 ] );
			if ( self::IAC === $c ) {
				$out .= chr( self::IAC );
				$i   += 2;
				continue;
			}
			if ( self::DO === $c || self::DONT === $c || self::WILL === $c || self::WONT === $c ) {
				if ( $i + 2 >= $n ) {
					$this->carry = substr( $data, $i );
					break;
				}
				$opt = ord( $data[ $i + 2 ] );
				if ( self::DO === $c ) {
					$replies .= chr( self::IAC ) . chr( self::WONT ) . chr( $opt );
				} elseif ( self::WILL === $c ) {
					$replies .= chr( self::IAC ) . chr( self::DONT ) . chr( $opt );
				}
				$i += 3;
				continue;
			}
			if ( self::SB === $c ) {
				$se = strpos( $data, chr( self::IAC ) . chr( self::SE ), $i );
				if ( false === $se ) {
					$this->carry = substr( $data, $i );
					break;
				}
				$i = $se + 2;
				continue;
			}
			$i += 2;
		}
		if ( '' !== $replies && $this->is_connected() ) {
			fwrite( $this->stream, $replies );
		}
		return $out;
	}

	/**
	 * لاگین کامل: منتظر Login:/Password: و سپس پرامپت WAP.
	 *
	 * @param string $user نام کاربری.
	 * @param string $pass رمز.
	 * @return string خروجی مرحله لاگین.
	 * @throws RuntimeException در صورت رد شدن.
	 */
	public function login( $user, $pass ) {
		list( $banner ) = $this->read_until( array( 'Login:', 'login:', 'WAP>', 'SU_WAP>' ), 12.0 );
		if ( false !== strpos( $banner, 'WAP>' ) || false !== strpos( $banner, 'SU_WAP>' ) ) {
			return $banner; // بدون احراز هویت وارد شده (نادر).
		}
		$this->send_line( $user );
		list( $out ) = $this->read_until( array( 'Password:', 'password:', 'WAP>', 'rror', 'rong', 'nvalid' ), 10.0 );
		if ( false === strpos( $out, 'assword' ) && false === strpos( $out, 'WAP>' ) ) {
			throw new RuntimeException( 'telnet: no password prompt — unexpected banner: ' . $this->clip( $banner ) );
		}
		if ( false !== strpos( $out, 'assword' ) ) {
			$this->send_line( $pass );
			list( $out2 ) = $this->read_until( array( 'WAP>', 'SU_WAP>', 'ogin:', 'rror', 'rong', 'nvalid', 'ail' ), 12.0 );
			if ( false === strpos( $out2, 'WAP>' ) ) {
				throw new RuntimeException( 'telnet: login rejected — ' . $this->clip( $out2 ) );
			}
			return $banner . $out . $out2;
		}
		return $banner . $out;
	}

	/**
	 * اجرای یک دستور و برگرداندن خروجی تمیز (بدون اکو و پرامپت).
	 *
	 * @param string $cmd     دستور.
	 * @param float  $timeout مهلت خواندن.
	 * @return string
	 */
	public function run( $cmd, $timeout = 15.0 ) {
		$this->send_line( $cmd );
		list( $out, $hit ) = $this->read_until( $this->prompts, $timeout );
		// حذف اکوی خط فرمان (در صورت روشن بودن اکو) و پرامپت‌ها از خروجی.
		$out = preg_replace( '/^' . preg_quote( $cmd, '/' ) . '/s', '', $out, 1 );
		foreach ( array( 'WAP(Dopra Linux) #', 'WAP(DOPRA Linux) #', 'SU_WAP>', 'WAP>' ) as $p ) {
			$out = str_replace( $p, '', $out );
		}
		$out = trim( $out, " \t\r\n" );
		return $out;
	}

	/**
	 * ورود به شل لینوکس: su (در صورت نیاز با رمز) و سپس shell.
	 *
	 * @param string $su_pass رمز su (خالی = بدون رمز مثل V3R018).
	 * @return bool موفقیت رسیدن به پرامپت شل.
	 */
	public function enter_shell( $su_pass = '' ) {
		$this->send_line( 'su' );
		list( $out ) = $this->read_until( array( 'SU_WAP>', 'assword:', 'WAP>' ), 8.0 );
		if ( false !== strpos( $out, 'assword:' ) ) {
			$this->send_line( $su_pass );
			list( $out ) = $this->read_until( array( 'SU_WAP>', 'WAP>', 'rror' ), 8.0 );
		}
		if ( false === strpos( $out, 'SU_WAP>' ) ) {
			return false;
		}
		$this->send_line( 'shell' );
		list( $out2 ) = $this->read_until( array( 'WAP(Dopra Linux) #', 'WAP(DOPRA Linux) #', '#' ), 8.0 );
		if ( false === strpos( $out2, '#' ) ) {
			return false;
		}
		// خاموش کردن اکوی ترمینال تا خروجی دستورات تمیز بماند.
		$this->send_line( 'stty -echo' );
		$this->read( 1.5, 0.4 );
		return true;
	}

	private function clip( $s, $len = 300 ) {
		$s = trim( preg_replace( '/\s+/', ' ', $s ) );
		return function_exists( 'mb_substr' ) ? mb_substr( $s, 0, $len ) : substr( $s, 0, $len );
	}
}
